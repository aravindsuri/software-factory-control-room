import argparse
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--role', required=True)
args = parser.parse_args()
root = Path('/workspace')
marker = root / '.swfactory-worker' / f'{args.role}.txt'
marker.parent.mkdir(exist_ok=True)
marker.write_text(f'Local contract harness completed the {args.role} story.\n', encoding='utf-8')
subprocess.run(['git','config','user.email','harness@swfactory.local'], cwd=root, check=True)
subprocess.run(['git','config','user.name','swfactory local harness'], cwd=root, check=True)
subprocess.run(['git','add',str(marker.relative_to(root))], cwd=root, check=True)
subprocess.run(['git','commit','-m',f'Implement {args.role} story with local harness'], cwd=root, check=True)
print(f'{{"status":"succeeded","role":"{args.role}","marker":"{marker}"}}')

