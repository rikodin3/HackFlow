"""GitHub evidence ingestion for semantic skill extraction.

This module implements the PRD's branched ingestion:
  - Path A: owned repositories use manifests, README, topics, and repo activity.
  - Path B: shared/forked repositories use global stack context plus user-authored PRs.

The extractor avoids fetching full repository contents. It collects compact
evidence records suitable for deterministic normalization and optional LLM
summarization.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

import requests

from src.modules.matching_engine.schemas import EvidenceSourceType, RepositoryIngestionPath, SkillEvidenceInput
from src.modules.matching_engine.scoring import recency_weight, source_weight
from src.modules.matching_engine.taxonomy import normalize_evidence
from src.web.services.github_service import get_headers

logger = logging.getLogger(__name__)

GRAPHQL_URL = "https://api.github.com/graphql"
MANIFEST_NAMES = {
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "build.gradle",
}


class GitHubRateLimitError(RuntimeError):
    pass


def parse_github_datetime(value: str | None) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class GitHubGraphQLClient:
    def __init__(self, token: str):
        self.token = token

    def execute(self, query: str, variables: Dict[str, Any] | None = None) -> Dict[str, Any]:
        response = requests.post(
            GRAPHQL_URL,
            json={"query": query, "variables": variables or {}},
            headers=get_headers(self.token),
            timeout=20,
        )
        remaining = response.headers.get("x-ratelimit-remaining")
        if remaining == "0":
            raise GitHubRateLimitError("GitHub GraphQL hourly rate limit exhausted.")
        if not response.ok:
            raise RuntimeError(f"GitHub GraphQL request failed: {response.status_code} {response.text[:300]}")
        payload = response.json()
        if payload.get("errors"):
            raise RuntimeError(f"GitHub GraphQL returned errors: {payload['errors']}")
        return payload.get("data", {})


def _extract_manifest_terms(filename: str, content: str) -> List[str]:
    terms: List[str] = []
    lowered = content.lower()
    known = [
        "react",
        "next",
        "tailwind",
        "fastapi",
        "django",
        "flask",
        "langchain",
        "crewai",
        "autogen",
        "openai",
        "gemini",
        "postgres",
        "supabase",
        "docker",
        "aws",
        "pgvector",
    ]
    for term in known:
        if term in lowered:
            terms.append(term)
    if filename == "requirements.txt":
        for line in content.splitlines():
            token = line.strip().split("==")[0].split(">=")[0].split("<=")[0]
            if token and not token.startswith("#"):
                terms.append(token)
    return sorted(set(terms))[:40]


def _decode_blob_text(node: Dict[str, Any] | None) -> str:
    if not node:
        return ""
    text = node.get("text")
    if text:
        return text
    byte_size = node.get("byteSize") or 0
    if byte_size > 100_000:
        return ""
    encoded = node.get("isBinary")
    if encoded:
        return ""
    return ""


def _fetch_root_files(client: GitHubGraphQLClient, owner: str, repo: str) -> Dict[str, str]:
    expressions = "\n".join(
        f'f{i}: object(expression: "HEAD:{name}") {{ ... on Blob {{ text byteSize isBinary }} }}'
        for i, name in enumerate(["README.md", *sorted(MANIFEST_NAMES)])
    )
    names = ["README.md", *sorted(MANIFEST_NAMES)]
    query = f"""
    query RepoRootFiles($owner: String!, $repo: String!) {{
      repository(owner: $owner, name: $repo) {{
        {expressions}
      }}
    }}
    """
    data = client.execute(query, {"owner": owner, "repo": repo})
    repository = data.get("repository") or {}
    files: Dict[str, str] = {}
    for index, name in enumerate(names):
        text = _decode_blob_text(repository.get(f"f{index}"))
        if text:
            files[name] = text[:30_000]
    return files


def _list_repositories(client: GitHubGraphQLClient, limit: int) -> List[Dict[str, Any]]:
    query = """
    query ViewerRepos($first: Int!, $after: String) {
      viewer {
        login
        repositories(first: $first, after: $after, orderBy: {field: UPDATED_AT, direction: DESC}, ownerAffiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER]) {
          pageInfo { hasNextPage endCursor }
          nodes {
            name
            nameWithOwner
            owner { login }
            isFork
            isPrivate
            pushedAt
            updatedAt
            createdAt
            primaryLanguage { name }
            repositoryTopics(first: 20) { nodes { topic { name } } }
            defaultBranchRef {
              target {
                ... on Commit {
                  history(first: 1) { nodes { committedDate } }
                }
              }
            }
            mentionableUsers(first: 5) { totalCount }
          }
        }
      }
    }
    """
    repos: List[Dict[str, Any]] = []
    after = None
    viewer_login = ""
    while len(repos) < limit:
        page_size = min(50, limit - len(repos))
        data = client.execute(query, {"first": page_size, "after": after})
        viewer = data.get("viewer") or {}
        viewer_login = viewer.get("login") or viewer_login
        connection = viewer.get("repositories") or {}
        for repo in connection.get("nodes") or []:
            repo["viewer_login"] = viewer_login
            repos.append(repo)
        page_info = connection.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        after = page_info.get("endCursor")
    return repos


def _list_user_prs(client: GitHubGraphQLClient, owner: str, repo: str, author: str, limit: int) -> List[Dict[str, Any]]:
    query = """
    query UserPullRequests($owner: String!, $repo: String!, $first: Int!, $after: String) {
      repository(owner: $owner, name: $repo) {
        pullRequests(first: $first, after: $after, states: [OPEN, MERGED, CLOSED], orderBy: {field: UPDATED_AT, direction: DESC}) {
          pageInfo { hasNextPage endCursor }
          nodes {
            number
            title
            bodyText
            merged
            mergedAt
            updatedAt
            createdAt
            author { login }
            files(first: 25) { nodes { path } }
          }
        }
      }
    }
    """
    prs: List[Dict[str, Any]] = []
    after = None
    while len(prs) < limit:
        data = client.execute(query, {"owner": owner, "repo": repo, "first": min(25, limit - len(prs)), "after": after})
        connection = ((data.get("repository") or {}).get("pullRequests") or {})
        for pr in connection.get("nodes") or []:
            if ((pr.get("author") or {}).get("login") or "").lower() == author.lower():
                prs.append(pr)
        page_info = connection.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        after = page_info.get("endCursor")
    return prs


def classify_repository(repo: Dict[str, Any]) -> RepositoryIngestionPath:
    viewer = (repo.get("viewer_login") or "").lower()
    owner = ((repo.get("owner") or {}).get("login") or "").lower()
    collaborator_count = ((repo.get("mentionableUsers") or {}).get("totalCount") or 1)
    if repo.get("isFork") or owner != viewer or collaborator_count > 3:
        return RepositoryIngestionPath.SHARED_OR_FORKED
    return RepositoryIngestionPath.SOLE_OWNER


def evidence_from_github(token: str, max_repositories: int = 20, max_prs_per_repo: int = 30) -> List[SkillEvidenceInput]:
    client = GitHubGraphQLClient(token)
    evidence: List[SkillEvidenceInput] = []
    repositories = _list_repositories(client, max_repositories)

    for repo in repositories:
        path = classify_repository(repo)
        full_name = repo.get("nameWithOwner") or ""
        owner, repo_name = full_name.split("/", 1)
        observed_at = (
            parse_github_datetime(repo.get("pushedAt"))
            or parse_github_datetime(repo.get("updatedAt"))
            or parse_github_datetime(repo.get("createdAt"))
        )
        topics = [
            (((node or {}).get("topic") or {}).get("name") or "")
            for node in (((repo.get("repositoryTopics") or {}).get("nodes")) or [])
        ]
        primary_language = ((repo.get("primaryLanguage") or {}).get("name") or "")

        try:
            root_files = _fetch_root_files(client, owner, repo_name)
        except Exception as exc:
            logger.warning("Could not fetch root files for %s: %s", full_name, exc)
            root_files = {}

        manifest_terms: List[str] = []
        for filename, text in root_files.items():
            if filename in MANIFEST_NAMES:
                manifest_terms.extend(_extract_manifest_terms(filename, text))

        stack_terms = sorted(set([primary_language, *topics, *manifest_terms]))

        if path == RepositoryIngestionPath.SOLE_OWNER:
            for term in stack_terms:
                category, concept, tools = normalize_evidence(term)
                evidence.append(
                    SkillEvidenceInput(
                        raw_skill=term,
                        category=category,
                        concept=concept,
                        tools=tools,
                        evidence_type=EvidenceSourceType.SOLE_OWNER_MANIFEST,
                        evidence_ref=f"github:{full_name}",
                        observed_at=observed_at,
                        confidence=0.78,
                        recency_weight=recency_weight(observed_at),
                        source_weight=source_weight(EvidenceSourceType.SOLE_OWNER_MANIFEST.value),
                        metadata={"repo": full_name, "ingestion_path": path.value},
                    )
                )
            readme = root_files.get("README.md", "")
            if readme:
                category, concept, tools = normalize_evidence(readme[:1200])
                evidence.append(
                    SkillEvidenceInput(
                        raw_skill=concept,
                        category=category,
                        concept=concept,
                        tools=tools,
                        evidence_type=EvidenceSourceType.SOLE_OWNER_README,
                        evidence_ref=f"github:{full_name}:README.md",
                        observed_at=observed_at,
                        confidence=0.72,
                        recency_weight=recency_weight(observed_at),
                        source_weight=source_weight(EvidenceSourceType.SOLE_OWNER_README.value),
                        metadata={"repo": full_name, "ingestion_path": path.value},
                    )
                )
        else:
            prs = _list_user_prs(client, owner, repo_name, repo.get("viewer_login") or "", max_prs_per_repo)
            for pr in prs:
                pr_observed_at = parse_github_datetime(pr.get("mergedAt")) or parse_github_datetime(pr.get("updatedAt"))
                files = [node.get("path") for node in (((pr.get("files") or {}).get("nodes")) or []) if node.get("path")]
                text = " ".join([pr.get("title") or "", pr.get("bodyText") or "", " ".join(files), " ".join(stack_terms)])
                category, concept, tools = normalize_evidence(text)
                evidence.append(
                    SkillEvidenceInput(
                        raw_skill=pr.get("title") or concept,
                        category=category,
                        concept=concept,
                        tools=tools,
                        evidence_type=EvidenceSourceType.AUTHORED_PR,
                        evidence_ref=f"github:{full_name}/pull/{pr.get('number')}",
                        observed_at=pr_observed_at,
                        confidence=0.88 if pr.get("merged") else 0.72,
                        recency_weight=recency_weight(pr_observed_at),
                        source_weight=source_weight(EvidenceSourceType.AUTHORED_PR.value),
                        metadata={
                            "repo": full_name,
                            "ingestion_path": path.value,
                            "global_stack": stack_terms,
                            "files_touched": files,
                            "merged": bool(pr.get("merged")),
                        },
                    )
                )

    return evidence
