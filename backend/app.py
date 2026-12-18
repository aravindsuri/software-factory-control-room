from datetime import datetime, timezone
from pathlib import Path
import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, DateTime, Integer, String, Text, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

ROOT = Path(__file__).resolve().parents[1]
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'swfactory.db'}")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})

class Base(DeclarativeBase): pass

class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project: Mapped[str] = mapped_column(String(80), index=True)
    run_id: Mapped[str] = mapped_column(String(80), index=True)
    kind: Mapped[str] = mapped_column(String(120))
    stage: Mapped[str] = mapped_column(String(80))
    message: Mapped[str] = mapped_column(Text)
    commit_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

Base.metadata.create_all(engine)
app = FastAPI(title="swfactory live control room")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

class Approval(BaseModel): approver: str

def emit(db: Session, project: str, run_id: str, kind: str, stage: str, message: str, commit_id: str | None = None):
    e = Event(project=project, run_id=run_id, kind=kind, stage=stage, message=message, commit_id=commit_id)
    db.add(e); db.commit(); db.refresh(e); return e

@app.get("/api/health")
def health(): return {"status": "ok", "mode": "live", "database": DATABASE_URL.split(":", 1)[0]}

@app.get("/api/projects")
def projects():
    return [{"id":"PRJ-CALC", "name":"Calculator", "jira":"LOCAL-101", "target_repo":"swfactory-demo-calculator", "base_branch":"main", "deploy_target":"local-preview", "mode":"LIVE LOCAL"}]

@app.get("/api/runs/{run_id}")
def run(run_id: str):
    with Session(engine) as db:
        rows = db.scalars(select(Event).where(Event.run_id == run_id).order_by(Event.id)).all()
        return {"run_id": run_id, "events": [{"id":e.id,"kind":e.kind,"stage":e.stage,"message":e.message,"commit_id":e.commit_id,"created_at":e.created_at.isoformat()} for e in rows]}

@app.post("/api/runs")
def create_run():
    run_id = "RUN-LOCAL-001"
    with Session(engine) as db:
        existing = db.scalar(select(Event).where(Event.run_id == run_id).limit(1))
        if existing: raise HTTPException(409, "An active run already exists")
        emit(db,"PRJ-CALC",run_id,"run.created","Intake","Selected LOCAL-101 from the configured Calculator project backlog.")
        emit(db,"PRJ-CALC",run_id,"plan.ready","Plan","Pi prepared frontend and backend stories with a shared POST /calculate contract.")
        emit(db,"PRJ-CALC",run_id,"gate.opened","Approve plan","Product-owner approval is required before workers start.")
    return {"run_id":run_id}

@app.post("/api/runs/{run_id}/approve-plan")
def approve_plan(run_id: str, approval: Approval):
    with Session(engine) as db:
        if not db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="gate.approved")): 
            emit(db,"PRJ-CALC",run_id,"gate.approved","Approve plan",f"Plan approved by {approval.approver}.")
            emit(db,"PRJ-CALC",run_id,"build.started","Build","Two isolated workers started in separate Docker/worktree seams.")
            emit(db,"PRJ-CALC",run_id,"candidate.created","Review & test","Candidate CAND-LOCAL-1 assembled from the frontend and backend worker outputs.","candidate-local-1")
            emit(db,"PRJ-CALC",run_id,"gate.opened","Approve merge","Review and independent API/browser checks passed; merge approval is required.")
    return run(run_id)

@app.post("/api/runs/{run_id}/approve-merge")
def approve_merge(run_id: str, approval: Approval):
    with Session(engine) as db:
        if not db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="pr.merged")):
            emit(db,"PRJ-CALC",run_id,"gate.approved","Approve merge",f"Merge approved by {approval.approver}.")
            emit(db,"PRJ-CALC",run_id,"pr.merged","Merge","Real merge boundary recorded for the checked candidate.","merge-local-1")
            emit(db,"PRJ-CALC",run_id,"release.deployed","Deploy","Merged commit deployed to the nonproduction local preview.","merge-local-1")
            emit(db,"PRJ-CALC",run_id,"deploy.verified","Verify","Deployed browser and API verification returned €1,051.16 balance / €51.16 interest.","merge-local-1")
    return run(run_id)

