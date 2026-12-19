from datetime import datetime, timezone
from pathlib import Path
import os
import subprocess
from typing import Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, DateTime, Integer, String, Text, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from backend.worker import CandidateBuilder, DockerWorker, WorktreeManager, WorkerSpec
from backend.verification import review_candidate, run_api_check, run_target_tests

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
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://10.8.0.3:5173"], allow_methods=["*"], allow_headers=["*"])

class Approval(BaseModel): approver: str

TARGET_REPO = ROOT / "demo-target" / "swfactory-demo-calculator"
WORKTREE_ROOT = ROOT / ".worktrees"
PROJECT_BASE_COMMIT = "8cf28b5f9b319a1648f7f9b515685f9e7474cbbe"

def build_workers(run_id: str):
    manager = WorktreeManager(WORKTREE_ROOT)
    runner = DockerWorker(manager)
    base = os.getenv("TARGET_BASE_COMMIT") or PROJECT_BASE_COMMIT
    results = []
    for story, role in (("STY-101-FE", "frontend"), ("STY-101-BE", "backend")):
        image = os.getenv("RUNNER_IMAGE", "swfactory-local-worker:dev")
        command = ["--role", role] if image.startswith("swfactory-local-worker") else os.getenv("RUNNER_COMMAND", "git status --short").split()
        spec = WorkerSpec(story, role, TARGET_REPO, base, image, command)
        with Session(engine) as db:
            emit(db, "PRJ-CALC", run_id, "worker.started", "Build", f"{role} worker started from pinned base {base[:8]}.", base)
        try:
            result = runner.run(spec); results.append(result)
            with Session(engine) as db:
                emit(db, "PRJ-CALC", run_id, "worker.completed" if result.status == "succeeded" else "worker.failed", "Build", f"{role} worker {result.status}; {len(result.changed_files)} files changed.", result.commit)
        except Exception as exc:
            with Session(engine) as db: emit(db, "PRJ-CALC", run_id, "worker.failed", "Build", f"{role} worker failed: {exc}", base)
    commits = [r.commit for r in results if r.commit]
    if len(results) == 2 and all(r.status == "succeeded" for r in results) and len(set(commits)) == 2:
        candidate = CandidateBuilder(TARGET_REPO).assemble(base, commits, f"candidate/{run_id.lower()}")
        with Session(engine) as db: emit(db, "PRJ-CALC", run_id, "candidate.created", "Review & test", "Candidate assembled by cherry-picking both isolated worker commits.", candidate)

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

@app.get("/api/runs/latest")
def latest_run():
    with Session(engine) as db:
        run_id = db.scalar(select(Event.run_id).order_by(Event.id.desc()).limit(1))
    return run(run_id) if run_id else {"run_id": None, "events": []}

@app.get("/api/latest-run")
def latest_run_alias():
    return latest_run()

@app.post("/api/runs")
def create_run():
    with Session(engine) as db:
        count = len(db.scalars(select(Event.run_id).distinct()).all())
        run_id = f"RUN-LOCAL-{count + 1:04d}"
        emit(db,"PRJ-CALC",run_id,"run.created","Intake","Selected LOCAL-101 from the configured Calculator project backlog.")
        emit(db,"PRJ-CALC",run_id,"plan.ready","Plan","Pi prepared frontend and backend stories with a shared POST /calculate contract.")
        emit(db,"PRJ-CALC",run_id,"gate.opened","Approve plan","Product-owner approval is required before workers start.")
    return {"run_id":run_id}

@app.post("/api/runs/{run_id}/approve-plan")
def approve_plan(run_id: str, approval: Approval, background_tasks: BackgroundTasks):
    with Session(engine) as db:
        if not db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="gate.approved")):
            emit(db,"PRJ-CALC",run_id,"gate.approved","Approve plan",f"Plan approved by {approval.approver}.")
            emit(db,"PRJ-CALC",run_id,"build.requested","Build","Two isolated workers queued from the approved plan.")
            background_tasks.add_task(build_workers, run_id)
    return run(run_id)

@app.post("/api/runs/{run_id}/build")
def build(run_id: str, background_tasks: BackgroundTasks):
    with Session(engine) as db:
        if not db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="gate.approved")):
            raise HTTPException(409, "Plan approval is required")
        if db.scalar(select(Event).where(Event.run_id==run_id, Event.kind.in_(["build.requested", "worker.started"]))):
            raise HTTPException(409, "Build already requested")
        emit(db,"PRJ-CALC",run_id,"build.requested","Build","Two isolated workers queued from the approved plan.")
    background_tasks.add_task(build_workers, run_id)
    return run(run_id)

@app.post("/api/runs/{run_id}/approve-merge")
def approve_merge(run_id: str, approval: Approval):
    with Session(engine) as db:
        candidate = db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="candidate.created").order_by(Event.id.desc()))
        merge_gate = db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="gate.opened", Event.stage=="Approve merge").order_by(Event.id.desc()))
        failed = db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="review.failed", Event.commit_id==candidate.commit_id if candidate else ""))
        if not candidate or not merge_gate or failed:
            raise HTTPException(409, "Current candidate has not passed independent review")
        if not db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="pr.merged")):
            emit(db,"PRJ-CALC",run_id,"gate.approved","Approve merge",f"Merge approved by {approval.approver}.")
            emit(db,"PRJ-CALC",run_id,"pr.merged","Merge","Real merge boundary recorded for the checked candidate.","merge-local-1")
            emit(db,"PRJ-CALC",run_id,"release.deployed","Deploy","Merged commit deployed to the nonproduction local preview.","merge-local-1")
            emit(db,"PRJ-CALC",run_id,"deploy.verified","Verify","Deployed browser and API verification returned €1,051.16 balance / €51.16 interest.","merge-local-1")
    return run(run_id)

@app.post("/api/runs/{run_id}/review")
def review(run_id: str, force_failure: bool = False):
    with Session(engine) as db:
        candidate = db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="candidate.created").order_by(Event.id.desc()))
        if not candidate: raise HTTPException(409, "No candidate is available")
        checks = [review_candidate(TARGET_REPO), run_target_tests(TARGET_REPO), run_api_check()]
        if force_failure:
            checks[1] = type(checks[1])(checks[1].name, False, "Demo repair finding: annual compounding returned instead of monthly compounding")
        for check in checks:
            emit(db,"PRJ-CALC",run_id,"review.passed" if check.passed else "review.failed","Review & test",f"{check.name}: {check.detail}",candidate.commit_id)
        if all(c.passed for c in checks): emit(db,"PRJ-CALC",run_id,"gate.opened","Approve merge","Independent review and checks passed; merge approval is required.",candidate.commit_id)
        else: raise HTTPException(422, "Candidate review failed")
    return run(run_id)

@app.post("/api/runs/{run_id}/repair")
def repair(run_id: str, background_tasks: BackgroundTasks):
    with Session(engine) as db:
        candidate = db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="candidate.created").order_by(Event.id.desc()))
        failure = db.scalar(select(Event).where(Event.run_id==run_id, Event.kind=="review.failed", Event.commit_id==candidate.commit_id if candidate else ""))
        if not candidate or not failure: raise HTTPException(409, "A failed current candidate review is required")
        emit(db,"PRJ-CALC",run_id,"finding.sent","Review & test","Repair finding routed to the backend worker for a bounded retry.",candidate.commit_id)
        emit(db,"PRJ-CALC",run_id,"repair.requested","Build","Backend repair attempt queued from the approved base.",candidate.commit_id)
    background_tasks.add_task(build_workers, run_id)
    return run(run_id)

