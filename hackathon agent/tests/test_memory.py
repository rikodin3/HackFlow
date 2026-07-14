import os
from uuid import uuid4

import pytest

from src.memory import Memory, HackathonRecord
from src.schemas import Hackathon


def test_memory_add_and_load():
    if not os.getenv("POSTGRES_URL"):
        pytest.skip("POSTGRES_URL not set")

    memory = Memory()
    test_url = f"https://example.com/test-{uuid4()}"

    hack = Hackathon(
        name="Test Hack",
        platform="devpost",
        url=test_url,
        tags=["ai"],
        description="Test description."
    )

    try:
        memory.add(hack)
        loaded = memory.load_all()

        assert any(item.url == hack.url for item in loaded)
        assert memory.is_known(hack.url)
    finally:
        with memory.SessionLocal() as session:
            session.query(HackathonRecord).filter_by(url=test_url).delete()
            session.commit()
