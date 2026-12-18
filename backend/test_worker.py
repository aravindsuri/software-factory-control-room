from pathlib import Path
import subprocess
from backend.worker import WorkerSpec, WorktreeManager

def test_worktree_is_created_from_pinned_commit(tmp_path):
    repo = tmp_path / 'repo'; repo.mkdir()
    subprocess.run(['git','init'], cwd=repo, check=True, capture_output=True)
    subprocess.run(['git','config','user.email','test@example.com'], cwd=repo, check=True)
    subprocess.run(['git','config','user.name','Test'], cwd=repo, check=True)
    (repo/'story.txt').write_text('base')
    subprocess.run(['git','add','.'], cwd=repo, check=True); subprocess.run(['git','commit','-m','base'], cwd=repo, check=True, capture_output=True)
    base=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
    spec=WorkerSpec('STY-1','backend',repo,base,'unused',['true'])
    manager=WorktreeManager(tmp_path/'worktrees'); path=manager.create(spec)
    assert (path/'story.txt').read_text() == 'base'
    assert subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip() == base
    manager.remove(repo,path)

