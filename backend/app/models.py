from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
class Profile(Base):
    __tablename__="candidate_profiles"; id: Mapped[int]=mapped_column(Integer, primary_key=True); name: Mapped[str]=mapped_column(String(200)); resume_text: Mapped[str]=mapped_column(Text); created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
class Application(Base):
    __tablename__="applications"; id: Mapped[int]=mapped_column(Integer, primary_key=True); profile_id: Mapped[int]=mapped_column(ForeignKey("candidate_profiles.id")); job_description: Mapped[str]=mapped_column(Text); company: Mapped[str|None]=mapped_column(String(200), nullable=True); role: Mapped[str|None]=mapped_column(String(200), nullable=True); source_url: Mapped[str|None]=mapped_column(String(1000), nullable=True); notes: Mapped[str|None]=mapped_column(Text, nullable=True); resume_type: Mapped[str]=mapped_column(String(20), default="fulltime"); language: Mapped[str]=mapped_column(String(5), default="en"); availability: Mapped[str|None]=mapped_column(String(200), nullable=True); status: Mapped[str]=mapped_column(String(60), default="DRAFT"); analysis: Mapped[dict|None]=mapped_column(JSON, nullable=True); proposal: Mapped[dict|None]=mapped_column(JSON, nullable=True); cover_brief: Mapped[dict|None]=mapped_column(JSON, nullable=True); created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
class Approval(Base):
    __tablename__="approvals"; id: Mapped[int]=mapped_column(Integer, primary_key=True); application_id: Mapped[int]=mapped_column(ForeignKey("applications.id")); kind: Mapped[str]=mapped_column(String(60)); decision: Mapped[dict]=mapped_column(JSON); created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
class Artifact(Base):
    __tablename__="artifacts"; id: Mapped[int]=mapped_column(Integer, primary_key=True); application_id: Mapped[int]=mapped_column(ForeignKey("applications.id")); kind: Mapped[str]=mapped_column(String(60)); path: Mapped[str]=mapped_column(String(1000)); checksum: Mapped[str]=mapped_column(String(64)); created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
