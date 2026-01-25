import os
import json
import asyncio
import logging
from typing import List, Optional
from dataclasses import dataclass

# Web Scraping Dependencies
from crawl4ai import AsyncWebCrawler
from bs4 import BeautifulSoup

# Vector Store Dependencies
from langchain_huggingface import HuggingFaceEmbeddings 
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

# Import Config
from .config import Config

# Configuration
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("HackathonAssistant")

class KnowledgeBase:
    def __init__(self, config: Config):
        self.config = config
        self.embeddings = HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL)
        self.vector_store = None
        self.raw_docs = [] 

    async def scrape_judging_criteria(self, url: str) -> tuple[str, dict]:
        """Scrapes the rules page and returns (text, structured_content)."""
        logger.info(f"Scraping {url}...")
        try:
            async with AsyncWebCrawler(verbose=True) as crawler:
                result = await crawler.arun(
                    url=url+'/rules',
                    js=True,
                    wait_for="body",
                    timeout=30000
                )

            if not result.success:
                logger.error(f"Scraping failed: {result.error_message}")
                return "", {}

            html = result.html
            soup = BeautifulSoup(html, "html.parser")
            
            # Flexible selector: try common IDs, fallback to body
            container = soup.select_one("#content") or soup.select_one("#main") or soup.body
            
            if not container:
                logger.warning("Container not found, returning empty.")
                return "", {}

            # Extract hierarchical structure
            structured = {}
            text = container.get_text(separator="\n", strip=True)
            return text, structured
        except Exception as e:
            logger.error(f"Exception during scraping: {e}")
            return "", {}

    def _chunk_by_headers(self, text: str) -> List[str]:
        """Split text by numbered sections (1., 2., 3., 1.1, etc).
        This is the primary chunking strategy."""
        lines = text.split('\n')
        chunks = []
        current_chunk = []
        
        for line in lines:
            stripped = line.strip()
            
            is_numbered_section = False
            if stripped and stripped[0].isdigit():
                match = stripped.split()[0] if stripped.split() else ""
                if match and all(c.isdigit() or c == '.' for c in match):
                    if '.' in match:
                        is_numbered_section = True
            
            if is_numbered_section and current_chunk:
                chunk_text = '\n'.join(current_chunk).strip()
                if chunk_text:  # Keep all chunks, even small ones for context
                    chunks.append(chunk_text)
                current_chunk = [line]
            else:
                current_chunk.append(line)
        
        if current_chunk:
            chunk_text = '\n'.join(current_chunk).strip()
            if chunk_text:
                chunks.append(chunk_text)
        
        logger.info(f"Created {len(chunks)} numbered-section chunks")
        print(f"[CHUNKS] Created {len(chunks)} chunks")
        
        return chunks

    def load_memory_and_build_index(self):
        """Loads hackathon data from memory.json, scrapes URLs, and builds FAISS index with header-based chunking."""
        if not os.path.exists(self.config.MEMORY_FILE):
            raise FileNotFoundError(f"{self.config.MEMORY_FILE} not found.")

        with open(self.config.MEMORY_FILE, "r") as f:
            hackathons = json.load(f)

        documents = []
        
        for item in hackathons:
            url = item.get("url")
            name = item.get("name")
            
            # Create rich fallback text from JSON metadata
            desc = item.get("description", "No description")
            tags = item.get("tags", [])
            start_date = item.get("start_date", "Unknown")
            deadline = item.get("submission_deadline", "Unknown")
            tags_text = ", ".join(tags) if tags else "No tags"
            
            fallback_text = f"""Hackathon: {name}
Description: {desc}
Tags: {tags_text}
Start Date: {start_date}
Submission Deadline: {deadline}"""
            
            if url and url != "Unknown":
                # Try to scrape the actual rules page
                scraped_text, _ = asyncio.run(self.scrape_judging_criteria(url))
                
                if scraped_text and len(scraped_text) > 100:
                    # Successful scrape - use it along with metadata
                    full_text = f"{fallback_text}\n\n--- DETAILED RULES ---\n{scraped_text}"
                    # Chunk by headers (h4/h5), fall back to word-based if needed
                    chunks = self._chunk_by_headers(full_text)
                    for chunk_idx, chunk in enumerate(chunks):
                        doc = Document(
                            page_content=chunk, 
                            metadata={
                                "source": url,
                                "hackathon": name,
                                "chunk": chunk_idx,
                                "total_chunks": len(chunks)
                            }
                        )
                        documents.append(doc)
                else:
                    # Fallback if scraping fails
                    doc = Document(
                        page_content=fallback_text,
                        metadata={"source": "hackathon agent\data\memory.json", "hackathon": name}
                    )
                    documents.append(doc)
                    logger.info(f"Using fallback for {name}")
            else:
                # No URL - use JSON data only
                doc = Document(
                    page_content=fallback_text,
                    metadata={"source": "hackathon agent\data\memory.json", "hackathon": name}
                )
                documents.append(doc)

        if not documents:
            logger.warning("No documents found/processed.")
            return

        logger.info(f"Creating index with {len(documents)} documents...")
        self.vector_store = FAISS.from_documents(documents, self.embeddings)
        self.vector_store.save_local(self.config.INDEX_DIR)
        logger.info(f"Index created and saved successfully with {len(documents)} documents.")

    def load_index(self):
        """Loads existing index if available."""
        if os.path.exists(self.config.INDEX_DIR):
            logger.info("Loading existing index...")
            self.vector_store = FAISS.load_local(
                self.config.INDEX_DIR, 
                self.embeddings, 
                allow_dangerous_deserialization=True
            )
            return True
        else:
            logger.info("No index found.")
            return False

    def retrieve(self, query: str, k: int = 4) -> List[Document]:
        """Retrieve similar documents."""
        if not self.vector_store:
            logger.warning("Vector store not initialized")
            return []
        
        docs = self.vector_store.similarity_search(query, k=k)
        logger.info(f"Retrieved {len(docs)} documents for query: '{query}'")
        return docs