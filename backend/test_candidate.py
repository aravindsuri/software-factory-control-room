import subprocess
from backend.worker import CandidateBuilder

def test_candidate_builder_cherry_picks_worker_commit(tmp_path):
    repo=tmp_path/'repo'; repo.mkdir(); subprocess.run(['git','init'],cwd=repo,check=True,capture_output=True)
    subprocess.run(['git','config','user.email','test@example.com'],cwd=repo,check=True); subprocess.run(['git','config','user.name','Test'],cwd=repo,check=True)
    (repo/'base.txt').write_text('base'); subprocess.run(['git','add','.'],cwd=repo,check=True); subprocess.run(['git','commit','-m','base'],cwd=repo,check=True,capture_output=True)
    base=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(); (repo/'worker.txt').write_text('worker'); subprocess.run(['git','add','.'],cwd=repo,check=True); subprocess.run(['git','commit','-m','worker'],cwd=repo,check=True,capture_output=True); worker=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
    candidate=CandidateBuilder(repo).assemble(base,[worker],'candidate/test')
    assert candidate != base
    assert (repo/'worker.txt').read_text() == 'worker'
    assert (repo/'worker.txt').exists()
