from dataclasses import dataclass
from pathlib import Path
import subprocess
import urllib.request, json

@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str

def review_candidate(repo: Path) -> CheckResult:
    forbidden = {'.env', 'credentials.json'}
    changed = subprocess.check_output(['git','-C',str(repo),'diff','--name-only','HEAD~2..HEAD'], text=True).splitlines()
    bad = [p for p in changed if Path(p).name in forbidden or p.startswith('.git/')]
    return CheckResult('read-only policy review', not bad, 'No forbidden files in candidate' if not bad else f'Forbidden files: {bad}')

def run_api_check(url: str = 'http://localhost:8100/calculate') -> CheckResult:
    request = urllib.request.Request(url, data=json.dumps({'principal':1000,'annual_rate_percent':5,'years':1}).encode(), headers={'Content-Type':'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(request, timeout=10) as response: body=json.loads(response.read())
        passed = body.get('balance') == 1051.16 and body.get('interest') == 51.16
        return CheckResult('API acceptance', passed, json.dumps(body))
    except Exception as exc: return CheckResult('API acceptance', False, str(exc))

def run_target_tests(repo: Path) -> CheckResult:
    proc = subprocess.run(['docker','compose','run','--rm','backend','python','-m','pytest','test_calculator.py','-q'], cwd=repo, capture_output=True, text=True, timeout=120)
    return CheckResult('independent target tests', proc.returncode == 0, (proc.stdout + proc.stderr)[-4000:])

