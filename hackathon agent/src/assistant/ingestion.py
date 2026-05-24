import asyncio
import logging
from pathlib import Path
from typing import List, Optional

from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from .config import Config
from .web_tools import WebSearchClient
from src.memory import Memory

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("HackathonAssistant")


class KnowledgeBase:
    def __init__(self, config: Config):
        self.config = config
        self.embeddings = HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL)
        self.vector_store = None
        self.web_search = WebSearchClient()

    async def scrape_judging_criteria(self, url: str) -> tuple[str, dict]:
        """Scrapes the rules page and returns (text, structured_content)."""
        logger.info("Scraping %s...", url)
        try:
            async with AsyncWebCrawler(verbose=True) as crawler:
                result = await crawler.arun(
                    url=url + "/rules",
                    js=True,
                    wait_for="body",
                    timeout=30000,
                )

            if not result.success:
                logger.error("Scraping failed: %s", result.error_message)
                return "", {}

            html = result.html
            soup = BeautifulSoup(html, "html.parser")

            container = soup.select_one("#content") or soup.select_one("#main") or soup.body
            if not container:
                logger.warning("Container not found, returning empty.")
                return "", {}

            structured = {}
            text = container.get_text(separator="\n", strip=True)
            return text, structured
        except Exception as exc:
            logger.error("Exception during scraping: %s", exc)
            return "", {}

    def _chunk_by_headers(self, text: str) -> List[str]:
        """Split text by numbered sections (1., 2., 3., 1.1, etc)."""
        lines = text.split("\n")
        chunks: List[str] = []
        current_chunk: List[str] = []

        for line in lines:
            stripped = line.strip()

            is_numbered_section = False
            if stripped and stripped[0].isdigit():
                match = stripped.split()[0] if stripped.split() else ""
                if match and all(c.isdigit() or c == "." for c in match):
                    if "." in match:
                        is_numbered_section = True

            if is_numbered_section and current_chunk:
                chunk_text = "\n".join(current_chunk).strip()
                if chunk_text:
                    chunks.append(chunk_text)
                current_chunk = [line]
            else:
                current_chunk.append(line)

        if current_chunk:
            chunk_text = "\n".join(current_chunk).strip()
            if chunk_text:
                chunks.append(chunk_text)

        logger.info("Created %d numbered-section chunks", len(chunks))
        return chunks

    def _normalize_text(self, text: str) -> str:
        return (text or "").strip().lower()

    def _normalize_url(self, url: str) -> str:
        normalized = self._normalize_text(url)
        return normalized.rstrip("/")

    def _build_fallback_text(self, item) -> str:
        desc = item.description or "No description"
        tags = item.tags or []
        start_date = item.start_date or "Unknown"
        deadline = item.submission_deadline or "Unknown"
        tags_text = ", ".join(tags) if tags else "No tags"

        return (
            f"Hackathon: {item.name}\n"
            f"Description: {desc}\n"
            f"Tags: {tags_text}\n"
            f"Start Date: {start_date}\n"
            f"Submission Deadline: {deadline}"
        )

    def _build_documents_for_hackathon(self, item) -> List[Document]:
        url = str(getattr(item, "url", "") or "").strip()
        name = getattr(item, "name", "Unknown")
        fallback_text = self._build_fallback_text(item)
        documents: List[Document] = []

        if url and url != "Unknown":
            try:
                scraped_text, _ = asyncio.run(self.scrape_judging_criteria(url))
            except Exception as exc:
                logger.warning("Scrape failed for %s: %s", url, exc)
                scraped_text = ""

            if scraped_text and len(scraped_text) > 100:
                full_text = f"{fallback_text}\n\n--- DETAILED RULES ---\n{scraped_text}"
                chunks = self._chunk_by_headers(full_text)
                for chunk_idx, chunk in enumerate(chunks):
                    documents.append(
                        Document(
                            page_content=chunk,
                            metadata={
                                "source": url,
                                "hackathon": name,
                                "hackathon_url": url,
                                "chunk": chunk_idx,
                                "total_chunks": len(chunks),
                                "doc_type": "rules",
                            },
                        )
                    )
            else:
                documents.append(
                    Document(
                        page_content=fallback_text,
                        metadata={
                            "source": "postgresql",
                            "hackathon": name,
                            "hackathon_url": url,
                            "doc_type": "metadata",
                        },
                    )
                )
                logger.info("Using fallback for %s", name)
        else:
            documents.append(
                Document(
                    page_content=fallback_text,
                    metadata={
                        "source": "postgresql",
                        "hackathon": name,
                        "hackathon_url": url,
                        "doc_type": "metadata",
                    },
                )
            )

        return documents

    def _save_index(self) -> None:
        if not self.vector_store:
            return
        Path(self.config.INDEX_DIR).mkdir(parents=True, exist_ok=True)
        self.vector_store.save_local(self.config.INDEX_DIR)

    def _docstore_items(self) -> dict:
        if not self.vector_store:
            return {}
        docstore = getattr(self.vector_store, "docstore", None)
        if not docstore:
            return {}
        store = getattr(docstore, "_dict", None)
        return store if isinstance(store, dict) else {}

    def _doc_matches_hackathon(self, doc: Document, hackathon) -> bool:
        target_url = self._normalize_url(getattr(hackathon, "url", ""))
        doc_url = self._normalize_url(
            doc.metadata.get("hackathon_url") or doc.metadata.get("source", "")
        )
        if target_url and doc_url and doc_url == target_url:
            return True

        target_name = self._normalize_text(getattr(hackathon, "name", ""))
        doc_name = self._normalize_text(doc.metadata.get("hackathon", ""))
        if target_name and doc_name and target_name == doc_name:
            return True

        return False

    def _delete_docs_for_hackathon(self, hackathon) -> int:
        docstore = self._docstore_items()
        if not docstore:
            return 0

        doc_ids = [
            doc_id
            for doc_id, doc in docstore.items()
            if self._doc_matches_hackathon(doc, hackathon)
        ]
        if not doc_ids:
            return 0

        if hasattr(self.vector_store, "delete"):
            try:
                self.vector_store.delete(ids=doc_ids)
                return len(doc_ids)
            except Exception as exc:
                logger.warning("Vector delete failed, rebuilding index: %s", exc)

        remaining_docs = [
            doc for doc_id, doc in docstore.items() if doc_id not in set(doc_ids)
        ]
        if remaining_docs:
            self.vector_store = FAISS.from_documents(remaining_docs, self.embeddings)
        else:
            self.vector_store = None

        return len(doc_ids)

    def _find_hackathon(self, identifier: str, hackathons: List) -> Optional[object]:
        if not identifier:
            return None

        normalized_id = self._normalize_text(identifier)
        if normalized_id.startswith("http"):
            target_url = self._normalize_url(identifier)
            for hackathon in hackathons:
                if self._normalize_url(getattr(hackathon, "url", "")) == target_url:
                    return hackathon
            return None

        matches = [
            h
            for h in hackathons
            if self._normalize_text(getattr(h, "name", "")) == normalized_id
        ]
        if not matches:
            matches = [
                h
                for h in hackathons
                if normalized_id in self._normalize_text(getattr(h, "name", ""))
            ]

        if len(matches) > 1:
            logger.warning(
                "Multiple hackathons match '%s'; using first match: %s",
                identifier,
                matches[0].name,
            )

        return matches[0] if matches else None

    def load_memory_and_build_index(self) -> bool:
        return self.rebuild_index_all()

    def rebuild_index_all(self) -> bool:
        """Rebuild the FAISS index from all scraped hackathons in memory."""
        memory_system = Memory()
        hackathons = memory_system.load_all()
        if not hackathons:
            logger.warning("No hackathons found in the database.")
            return False

        documents: List[Document] = []
        for item in hackathons:
            documents.extend(self._build_documents_for_hackathon(item))

        if not documents:
            logger.warning("No documents found/processed.")
            return False

        logger.info("Creating index with %d documents...", len(documents))
        self.vector_store = FAISS.from_documents(documents, self.embeddings)
        self._save_index()
        logger.info("Index created and saved successfully with %d documents.", len(documents))
        return True

    def rebuild_index_for_hackathon(self, identifier: str) -> bool:
        """Rebuild the FAISS index entries for a specific hackathon."""
        memory_system = Memory()
        hackathons = memory_system.load_all()
        hackathon = self._find_hackathon(identifier, hackathons)
        if not hackathon:
            logger.warning("No hackathon matched identifier: %s", identifier)
            return False

        documents = self._build_documents_for_hackathon(hackathon)
        if not documents:
            logger.warning("No documents generated for %s", hackathon.name)
            return False

        if not self.vector_store:
            self.load_index()

        if self.vector_store:
            removed = self._delete_docs_for_hackathon(hackathon)
            if removed:
                logger.info("Removed %d documents for %s", removed, hackathon.name)
            self.vector_store.add_documents(documents)
        else:
            self.vector_store = FAISS.from_documents(documents, self.embeddings)

        self._save_index()
        logger.info("Index updated for %s", hackathon.name)
        return True

    def load_index(self) -> bool:
        """Loads existing index if available."""
        if Path(self.config.INDEX_DIR).exists():
            logger.info("Loading existing index...")
            self.vector_store = FAISS.load_local(
                self.config.INDEX_DIR,
                self.embeddings,
                allow_dangerous_deserialization=self.config.ALLOW_DANGEROUS_DESERIALIZATION,
            )
            return True

        logger.info("No index found.")
        return False

    def retrieve(self, query: str, k: int = 4) -> List[Document]:
        """Retrieve similar documents."""
        if not self.vector_store:
            logger.warning("Vector store not initialized")
            return []

        docs = self.vector_store.similarity_search(query, k=k)
        logger.info("Retrieved %d documents for query: '%s'", len(docs), query)
        return docs

    def search_web(self, query: str, max_results: int = 3, max_chars: int = 4000) -> List[Document]:
        """Fetch web pages and return them as documents for fallback context."""
        results = self.web_search.search(query, max_results=max_results)
        documents: List[Document] = []

        for result in results:
            text = self.web_search.fetch_page_text(result.url, max_chars=max_chars)
            if not text:
                continue
            documents.append(
                Document(
                    page_content=text,
                    metadata={
                        "source": result.url,
                        "title": result.title,
                        "snippet": result.snippet,
                        "provider": "duckduckgo",
                    },
                )
            )

        return documents
