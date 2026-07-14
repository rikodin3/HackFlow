"""Persistent storage layer for the agent (PostgreSQL)."""

import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, create_engine, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, insert as pg_insert
from sqlalchemy.orm import declarative_base, sessionmaker

from src.schemas import Hackathon
from src.settings import Settings
from src.web.database import Base

logger = logging.getLogger(__name__)
settings = Settings()


class HackathonRecord(Base):
    """SQLAlchemy model for hackathons."""

    __tablename__ = "hackathons"

    url = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    platform = Column(String, nullable=False)
    start_date = Column(String, nullable=True)
    submission_deadline = Column(String, nullable=True)
    duration_days = Column(Integer, nullable=True)
    location = Column(String, nullable=True)
    location_mode = Column(String, nullable=True)  # 'online', 'in-person', 'hybrid'
    tags = Column(JSONB, nullable=True)
    status = Column(String, nullable=False, default="open")  # 'upcoming', 'open', 'ended'
    
    prize = Column(String, nullable=True)
    prize_value = Column(Float, nullable=False, default=0.0)
    prize_currency = Column(String, nullable=False, default="USD")
    prize_breakdown = Column(JSONB, nullable=True)
    
    registrations_count = Column(Integer, nullable=False, default=0)
    participant_velocity = Column(Float, nullable=False, default=0.0)
    
    organizer_name = Column(String, nullable=True)
    organizer_url = Column(String, nullable=True)
    managed_by_platform = Column(Boolean, nullable=False, default=False)
    
    featured = Column(Boolean, nullable=False, default=False)
    description = Column(Text, nullable=True)
    thumbnail_url = Column(String, nullable=True)
    eligibility_rules = Column(JSONB, nullable=True)
    time_left_text = Column(String, nullable=True)
    embedding = Column(Vector(384), nullable=True)

    tfidf_score = Column(Float, nullable=False, default=0.0)
    embedding_score = Column(Float, nullable=False, default=0.0)
    prize_score = Column(Float, nullable=False, default=0.0)
    popularity_score = Column(Float, nullable=False, default=0.0)
    urgency_score = Column(Float, nullable=False, default=0.0)
    competition_score = Column(Float, nullable=False, default=0.0)

    relevance_score = Column(Float, nullable=False, default=0.0)
    discovered_at = Column(DateTime(timezone=True), nullable=True)
    last_seen_at = Column(DateTime(timezone=True), nullable=True)
    last_updated_at = Column(DateTime(timezone=True), nullable=True)


class HackathonSnapshot(Base):
    """SQLAlchemy model for hackathon registration snapshots (for velocity tracking)."""

    __tablename__ = "hackathon_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    hackathon_url = Column(String, ForeignKey("hackathons.url", ondelete="CASCADE"), nullable=False)
    captured_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    registrations_count = Column(Integer, nullable=False)
    prize_value = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("hackathon_url", "captured_at", name="uq_hackathon_url_captured_at"),
    )


class Organizer(Base):
    """SQLAlchemy model for tracking organizer profile and reputation."""

    __tablename__ = "organizers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    platform = Column(String, nullable=True)
    url = Column(String, nullable=True)
    hackathon_count = Column(Integer, nullable=False, default=0)
    avg_prize_value = Column(Float, nullable=False, default=0.0)
    reputation_tier = Column(String, nullable=False, default="unknown")  # 'top-tier', 'established', 'new', 'unknown'
    first_seen_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class Memory:
    """Handles persistence and deduplication of hackathons in PostgreSQL."""

    def __init__(self):
        if not settings.POSTGRES_URL:
            raise ValueError("POSTGRES_URL is not set. Configure it before using Memory.")

        self.engine = create_engine(settings.POSTGRES_URL, pool_pre_ping=True, future=True)
        try:
            with self.engine.begin() as conn:
                conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        except Exception as exc:
            raise RuntimeError(
                "pgvector extension is required. Install it and run: CREATE EXTENSION vector;"
            ) from exc
        
        self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        Base.metadata.create_all(self.engine)
        
        # Ensure all columns are dynamically created if the table already existed
        try:
            with self.engine.begin() as conn:
                conn.exec_driver_sql(
                    "ALTER TABLE hackathons ADD COLUMN IF NOT EXISTS embedding vector(384)"
                )
                cols = [
                    ("duration_days", "INTEGER"),
                    ("location_mode", "VARCHAR"),
                    ("status", "VARCHAR DEFAULT 'open'"),
                    ("prize_currency", "VARCHAR DEFAULT 'USD'"),
                    ("prize_breakdown", "JSONB"),
                    ("participant_velocity", "FLOAT DEFAULT 0.0"),
                    ("organizer_name", "VARCHAR"),
                    ("organizer_url", "VARCHAR"),
                    ("managed_by_platform", "BOOLEAN DEFAULT FALSE"),
                    ("thumbnail_url", "VARCHAR"),
                    ("eligibility_rules", "JSONB"),
                    ("time_left_text", "VARCHAR"),
                    ("urgency_score", "FLOAT DEFAULT 0.0"),
                    ("competition_score", "FLOAT DEFAULT 0.0"),
                ]
                for col_name, col_type in cols:
                    conn.exec_driver_sql(
                        f"ALTER TABLE hackathons ADD COLUMN IF NOT EXISTS {col_name} {col_type}"
                    )
        except Exception as exc:
            logger.warning(f"Failed to ensure dynamic columns in memory init: {exc}")

    def _utc_now(self) -> datetime:
        return datetime.now(timezone.utc)

    def _parse_iso(self, dt_str: Optional[str]) -> Optional[datetime]:
        if not dt_str:
            return None
        try:
            return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        except ValueError:
            return None

    def _record_to_hackathon(self, record: HackathonRecord) -> Hackathon:
        return Hackathon(
            name=record.name,
            platform=record.platform,
            url=record.url,
            start_date=record.start_date,
            submission_deadline=record.submission_deadline,
            duration_days=record.duration_days,
            location=record.location,
            location_mode=record.location_mode,
            tags=record.tags or [],
            status=record.status or "open",
            prize=record.prize,
            prize_value=record.prize_value or 0.0,
            prize_currency=record.prize_currency or "USD",
            prize_breakdown=record.prize_breakdown or [],
            registrations_count=record.registrations_count or 0,
            participant_velocity=record.participant_velocity or 0.0,
            organizer_name=record.organizer_name,
            organizer_url=record.organizer_url,
            managed_by_platform=bool(record.managed_by_platform),
            featured=bool(record.featured),
            description=record.description,
            thumbnail_url=record.thumbnail_url,
            eligibility_rules=record.eligibility_rules or [],
            time_left_text=record.time_left_text,
            embedding=list(record.embedding) if record.embedding is not None else None,
            tfidf_score=record.tfidf_score or 0.0,
            embedding_score=record.embedding_score or 0.0,
            prize_score=record.prize_score or 0.0,
            popularity_score=record.popularity_score or 0.0,
            urgency_score=record.urgency_score or 0.0,
            competition_score=record.competition_score or 0.0,
            relevance_score=record.relevance_score or 0.0,
            discovered_at=record.discovered_at.isoformat() if record.discovered_at else None,
            last_seen_at=record.last_seen_at.isoformat() if record.last_seen_at else None,
            last_updated_at=record.last_updated_at.isoformat() if record.last_updated_at else None,
        )

    def _hackathon_payload(self, hackathon: Hackathon, now: datetime) -> dict:
        return {
            "url": str(hackathon.url),
            "name": hackathon.name,
            "platform": hackathon.platform,
            "start_date": hackathon.start_date,
            "submission_deadline": hackathon.submission_deadline,
            "duration_days": hackathon.duration_days,
            "location": hackathon.location,
            "location_mode": hackathon.location_mode,
            "tags": hackathon.tags or [],
            "status": hackathon.status or "open",
            "prize": hackathon.prize,
            "prize_value": float(hackathon.prize_value or 0.0),
            "prize_currency": hackathon.prize_currency or "USD",
            "prize_breakdown": hackathon.prize_breakdown or [],
            "registrations_count": int(hackathon.registrations_count or 0),
            "participant_velocity": float(hackathon.participant_velocity or 0.0),
            "organizer_name": hackathon.organizer_name,
            "organizer_url": hackathon.organizer_url,
            "managed_by_platform": bool(hackathon.managed_by_platform),
            "featured": bool(hackathon.featured),
            "description": hackathon.description,
            "thumbnail_url": hackathon.thumbnail_url,
            "eligibility_rules": hackathon.eligibility_rules or [],
            "time_left_text": hackathon.time_left_text,
            "embedding": [float(v) for v in hackathon.embedding] if hackathon.embedding else None,
            "tfidf_score": float(hackathon.tfidf_score or 0.0),
            "embedding_score": float(hackathon.embedding_score or 0.0),
            "prize_score": float(hackathon.prize_score or 0.0),
            "popularity_score": float(hackathon.popularity_score or 0.0),
            "urgency_score": float(hackathon.urgency_score or 0.0),
            "competition_score": float(hackathon.competition_score or 0.0),
            "relevance_score": float(hackathon.relevance_score or 0.0),
            "discovered_at": self._parse_iso(hackathon.discovered_at) or now,
            "last_seen_at": now,
            "last_updated_at": now,
        }

    def load_all(self) -> List[Hackathon]:
        """Load all known hackathons from the database."""
        with self.SessionLocal() as session:
            rows = session.query(HackathonRecord).all()
            return [self._record_to_hackathon(row) for row in rows]

    def has_items(self) -> bool:
        """Check whether memory has any stored hackathons."""
        with self.SessionLocal() as session:
            return session.query(HackathonRecord.url).first() is not None

    def is_known(self, url: str) -> bool:
        """Check if hackathon URL is already in memory."""
        with self.SessionLocal() as session:
            return session.query(HackathonRecord.url).filter_by(url=url).first() is not None

    def add(self, hackathon: Hackathon):
        """Add a new hackathon to storage (upsert)."""
        self.upsert(hackathon)

    def upsert(self, hackathon: Hackathon):
        """Insert or update a hackathon, refreshing last_seen timestamps."""
        now = self._utc_now()
        
        # 1. Compute participant velocity
        velocity = self.compute_velocity(hackathon.url, hackathon.registrations_count, now)
        hackathon.participant_velocity = velocity
        
        payload = self._hackathon_payload(hackathon, now)

        update_values = dict(payload)
        update_values["discovered_at"] = HackathonRecord.__table__.c.discovered_at
        if payload.get("embedding") is None:
            update_values.pop("embedding", None)

        stmt = pg_insert(HackathonRecord.__table__).values(**payload)
        stmt = stmt.on_conflict_do_update(index_elements=["url"], set_=update_values)

        with self.SessionLocal() as session:
            try:
                session.execute(stmt)
                session.commit()
                # 2. Record registrations count snapshot
                self.record_snapshot(hackathon.url, hackathon.registrations_count, hackathon.prize_value, now)
                # 3. Update organizer reputation
                if hackathon.organizer_name:
                    from src.scrapers.organizer_tracker import update_organizer_reputation
                    update_organizer_reputation(session, hackathon.organizer_name, hackathon.platform, hackathon.organizer_url)
                    session.commit()
            except Exception as e:
                session.rollback()
                logger.error(f"Failed to upsert hackathon {hackathon.name}: {e}")
                raise
        logger.debug(f"Stored hackathon: {hackathon.name}")

    def record_snapshot(self, url: str, registrations: int, prize: float, now: datetime):
        """Record registrations count snapshot for velocity tracking."""
        payload = {
            "hackathon_url": url,
            "captured_at": now,
            "registrations_count": registrations,
            "prize_value": prize,
        }
        stmt = pg_insert(HackathonSnapshot.__table__).values(**payload)
        stmt = stmt.on_conflict_do_nothing(index_elements=["hackathon_url", "captured_at"])
        with self.SessionLocal() as session:
            try:
                session.execute(stmt)
                session.commit()
            except Exception as e:
                session.rollback()
                logger.warning(f"Failed to record snapshot for {url}: {e}")

    def compute_velocity(self, url: str, current_regs: int, now: datetime, lookback_hours: int = 48) -> float:
        """Compute registrations/day over the lookback window."""
        from sqlalchemy import text
        stmt = text("""
            SELECT registrations_count, captured_at
            FROM hackathon_snapshots
            WHERE hackathon_url = :url
              AND captured_at > :lookback
            ORDER BY captured_at ASC
            LIMIT 1
        """)
        lookback_time = now - timedelta(hours=lookback_hours)
        with self.SessionLocal() as session:
            try:
                row = session.execute(stmt, {"url": url, "lookback": lookback_time}).first()
                if row:
                    old_regs, old_time = row
                    # Ensure timezone-aware datetime for calculation
                    if old_time.tzinfo is None:
                        old_time = old_time.replace(tzinfo=timezone.utc)
                    time_diff = now - old_time
                    days_diff = time_diff.total_seconds() / 86400.0
                    if days_diff > 0.01:
                        return max(0.0, float(current_regs - old_regs) / days_diff)
            except Exception as e:
                logger.warning(f"Error computing velocity for {url}: {e}")
        return 0.0

    def replace_all(self, hackathons: List[Hackathon]):
        """Replace memory with a new list of hackathons in a transaction."""
        now = self._utc_now()
        payloads = [self._hackathon_payload(h, now) for h in hackathons]
        with self.SessionLocal() as session:
            try:
                session.query(HackathonRecord).delete()
                if payloads:
                    session.bulk_insert_mappings(HackathonRecord, payloads)
                session.commit()
            except Exception as e:
                session.rollback()
                logger.error(f"Failed to replace_all hackathons: {e}")
                raise

    def update_score(self, url: str, new_score: float):
        """Update score of an existing hackathon."""
        with self.SessionLocal() as session:
            session.query(HackathonRecord).filter_by(url=url).update(
                {
                    "relevance_score": float(new_score),
                    "last_updated_at": self._utc_now(),
                }
            )
            session.commit()