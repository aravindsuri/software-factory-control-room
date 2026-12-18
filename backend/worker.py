"""Isolated worker seam: every story gets its own worktree and container."""
from dataclasses import dataclass, asdict
from pathlib import Path
import json, os, shutil, subprocess, uuid

@dataclass
class WorkerSpec:
    story_id: str
    role: str
    repo: Path
    base_commit: str
    image: str
    command: list[str]
    timeout_seconds: int = 900
    allowed_paths: tuple[str, ...] = ()

@dataclass
class WorkerResult:
    story_id: str
    role: str
    status: str
    container_id: str | None
    worktree: str
    commit: str | None
    changed_files: list[str]
    stdout: str
    stderr: str
    duration_seconds: float

def git(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

class WorktreeManager:
    def __init__(self, root: Path): self.root = root
    def create(self, spec: WorkerSpec) -> Path:
        path = self.root / f"{spec.story_id}-{uuid.uuid4().hex[:8]}"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists(): shutil.rmtree(path)
        subprocess.run(["git", "-C", str(spec.repo), "worktree", "add", "--detach", str(path), spec.base_commit], check=True, capture_output=True, text=True)
        return path
    def remove(self, repo: Path, path: Path):
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(path)], check=True, capture_output=True, text=True)

class DockerWorker:
    def __init__(self, worktrees: WorktreeManager): self.worktrees = worktrees
    def run(self, spec: WorkerSpec) -> WorkerResult:
        import time
        started = time.monotonic(); path = self.worktrees.create(spec); container = None
        try:
            args = ["docker", "run", "--rm", "--label", f"swfactory.story={spec.story_id}", "--label", f"swfactory.role={spec.role}", "-v", f"{path}:/workspace", "-w", "/workspace"]
            args += [spec.image, *spec.command]
            proc = subprocess.run(args, capture_output=True, text=True, timeout=spec.timeout_seconds)
            tracked = git(path, "diff", "--name-only", spec.base_commit).splitlines()
            untracked = [line[3:] for line in git(path, "status", "--porcelain").splitlines() if line.startswith("?? ")]
            files = sorted(set(tracked + untracked))
            commit = None
            if proc.returncode == 0 and files:
                subprocess.run(["git", "-C", str(path), "config", "user.email", "swfactory@local"], check=True, capture_output=True, text=True)
                subprocess.run(["git", "-C", str(path), "config", "user.name", "swfactory runner"], check=True, capture_output=True, text=True)
                subprocess.run(["git", "-C", str(path), "add", "--", *files], check=True, capture_output=True, text=True)
                subprocess.run(["git", "-C", str(path), "commit", "-m", f"Implement {spec.story_id} with {spec.role} worker"], check=True, capture_output=True, text=True)
                commit = git(path, "rev-parse", "HEAD")
            status = "succeeded" if proc.returncode == 0 else "failed"
            return WorkerResult(spec.story_id, spec.role, status, container, str(path), commit, files, proc.stdout[-20000:], proc.stderr[-20000:], round(time.monotonic()-started, 2))
        finally:
            self.worktrees.remove(spec.repo, path)

class CandidateBuilder:
    """Integrate worker commits into a fresh candidate branch from the pinned base."""
    def __init__(self, repo: Path): self.repo = repo
    def assemble(self, base_commit: str, commits: list[str], branch: str) -> str:
        subprocess.run(["git", "-C", str(self.repo), "switch", "--detach", base_commit], check=True, capture_output=True, text=True)
        subprocess.run(["git", "-C", str(self.repo), "switch", "-C", branch], check=True, capture_output=True, text=True)
        for commit in commits:
            if commit != base_commit:
                subprocess.run(["git", "-C", str(self.repo), "cherry-pick", commit], check=True, capture_output=True, text=True)
        return git(self.repo, "rev-parse", "HEAD")

def write_result(result: WorkerResult, output: Path):
    output.parent.mkdir(parents=True, exist_ok=True); output.write_text(json.dumps(asdict(result), indent=2), encoding="utf-8")

