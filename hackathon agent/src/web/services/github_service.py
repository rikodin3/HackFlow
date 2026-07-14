import logging
import requests
from typing import List, Dict, Optional
from src.web.config import settings

logger = logging.getLogger(__name__)

GITHUB_API_URL = "https://api.github.com"


class GitHubServiceError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def get_headers(token: str) -> Dict[str, str]:
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "HackFlow-App",
    }


def exchange_oauth_code(code: str) -> Dict:
    """Exchanges authorization code for access token."""
    url = "https://github.com/login/oauth/access_token"
    payload = {
        "client_id": settings.GITHUB_CLIENT_ID,
        "client_secret": settings.GITHUB_CLIENT_SECRET,
        "code": code,
    }
    headers = {"Accept": "application/json"}
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        if not response.ok:
            raise GitHubServiceError(response.status_code, "GitHub OAuth token exchange failed")
        
        data = response.json()
        if "error" in data:
            raise GitHubServiceError(400, data.get("error_description", "OAuth error"))
        return data
    except requests.RequestException as e:
        logger.error(f"GitHub oauth exchange request failed: {e}")
        raise GitHubServiceError(502, "Failed to connect to GitHub OAuth server")


def get_user_profile(token: str) -> Dict:
    """Fetches user profile information from GitHub."""
    url = f"{GITHUB_API_URL}/user"
    try:
        res = requests.get(url, headers=get_headers(token), timeout=10)
        if not res.ok:
            raise GitHubServiceError(res.status_code, f"Failed to get GitHub user: {res.text}")
        return res.json()
    except requests.RequestException as e:
        raise GitHubServiceError(502, f"Failed to connect to GitHub: {e}")


def list_user_repos(token: str) -> List[Dict]:
    """Lists repositories accessible to the user."""
    url = f"{GITHUB_API_URL}/user/repos?per_page=100&sort=updated"
    try:
        res = requests.get(url, headers=get_headers(token), timeout=10)
        if not res.ok:
            raise GitHubServiceError(res.status_code, f"Failed to list GitHub repos: {res.text}")
        return res.json()
    except requests.RequestException as e:
        raise GitHubServiceError(502, f"Failed to connect to GitHub: {e}")


def get_repo_details(token: str, owner: str, repo: str) -> Dict:
    """Fetches details of a specific repository."""
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}"
    try:
        res = requests.get(url, headers=get_headers(token), timeout=10)
        if not res.ok:
            raise GitHubServiceError(res.status_code, f"Failed to get repo details: {res.text}")
        return res.json()
    except requests.RequestException as e:
        raise GitHubServiceError(502, f"Failed to connect to GitHub: {e}")


def create_repository(
    token: str,
    name: str,
    private: bool = True,
    description: Optional[str] = None,
    auto_init: bool = True,
    gitignore_template: Optional[str] = None,
) -> Dict:
    """Creates a new repository on GitHub for the authenticated user."""
    url = f"{GITHUB_API_URL}/user/repos"
    payload = {
        "name": name,
        "private": private,
        "auto_init": auto_init,
    }
    if description:
        payload["description"] = description
    if gitignore_template:
        payload["gitignore_template"] = gitignore_template

    try:
        res = requests.post(url, json=payload, headers=get_headers(token), timeout=15)
        if not res.ok:
            raise GitHubServiceError(res.status_code, f"Failed to create repository: {res.text}")
        return res.json()
    except requests.RequestException as e:
        raise GitHubServiceError(502, f"Failed to connect to GitHub: {e}")


def register_webhook(
    token: str,
    owner: str,
    repo: str,
    callback_url: str,
    secret: str,
) -> Dict:
    """Registers a webhook on the repository for collaboration sync."""
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/hooks"
    payload = {
        "name": "web",
        "active": True,
        "events": ["push", "pull_request", "issues", "issue_comment", "create", "delete"],
        "config": {
            "url": callback_url,
            "content_type": "json",
            "secret": secret,
            "insecure_ssl": "0",
        },
    }
    try:
        res = requests.post(url, json=payload, headers=get_headers(token), timeout=10)
        if not res.ok:
            raise GitHubServiceError(res.status_code, f"Failed to register webhook: {res.text}")
        return res.json()
    except requests.RequestException as e:
        raise GitHubServiceError(502, f"Failed to connect to GitHub: {e}")


def delete_webhook(token: str, owner: str, repo: str, hook_id: int):
    """Deletes a registered webhook."""
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/hooks/{hook_id}"
    try:
        res = requests.delete(url, headers=get_headers(token), timeout=10)
        if res.status_code != 204 and not res.ok:
            logger.warning(f"Failed to delete GitHub webhook {hook_id}: {res.text}")
    except requests.RequestException as e:
        logger.error(f"Failed to connect to GitHub to delete webhook: {e}")


def fetch_repo_feed(token: str, owner: str, repo: str) -> Dict[str, List[Dict]]:
    """Fetches commits, PRs, and issues for initial sync seeding."""
    headers = get_headers(token)
    commits_url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/commits?per_page=20"
    prs_url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls?state=open&per_page=20"
    issues_url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/issues?state=open&per_page=30"
    
    feed = {
        "commits": [],
        "prs": [],
        "issues": [],
    }
    
    try:
        # Commits
        res = requests.get(commits_url, headers=headers, timeout=10)
        if res.ok:
            feed["commits"] = res.json()
        
        # PRs
        res = requests.get(prs_url, headers=headers, timeout=10)
        if res.ok:
            feed["prs"] = res.json()
            
        # Issues
        res = requests.get(issues_url, headers=headers, timeout=10)
        if res.ok:
            # GitHub issues API returns both PRs and issues. We filter out PRs (which have pull_request key)
            raw_issues = res.json()
            feed["issues"] = [i for i in raw_issues if "pull_request" not in i]
            
    except requests.RequestException as e:
        logger.error(f"Failed to fetch initial repository feed from GitHub: {e}")
        # Return partial data if some requests succeeded
        
    return feed
