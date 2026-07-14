# src/user_memory.py
import json
import logging
from pathlib import Path
from typing import Optional
from pydantic import ValidationError
from src.schemas import UserProfile
from src.settings import DATA_DIR

logger = logging.getLogger(__name__)

class UserMemory:
    def __init__(self, file_path: Path = DATA_DIR / "user_profile.json"):
        self.file_path = file_path
        
        # Create the data directory if it doesn't exist so you can save files there later
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def get_user_profile(self) -> Optional[UserProfile]:
        if not self.file_path.exists():
            print(f"❌ File not found at: {self.file_path.absolute()}")
            return None
        
        try:
            with open(self.file_path, "r") as f:
                data = json.load(f)
            
            # Try to validate the data against the schema
            return UserProfile(**data)
            
        except json.JSONDecodeError as e:
            print(f"❌ JSON Syntax Error in user_profile.json: {e}")
            return None
        except ValidationError as e:
            print(f"❌ Data Error: Your profile data doesn't match the required format.")
            print(f"   Details: {e}")
            return None
        except Exception as e:
            print(f"❌ Unknown Error loading profile: {e}")
            return None