import os
from dataclasses import dataclass
from typing import Optional

# Get the absolute path to the hackathon agent directory
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))

@dataclass
class Config:
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    
    # Groq Model Definitions
    MODEL_HEAVYWEIGHT: str = "llama-3.3-70b-versatile"
    MODEL_LIGHTWEIGHT: str = "llama-3.1-8b-instant"
    
    # Embedding: Using the updated package class
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    
    MEMORY_FILE: str = os.path.join(PROJECT_ROOT, "data/memory.json")
    INDEX_DIR: str = os.path.join(PROJECT_ROOT, "src/assistant/faiss_index")