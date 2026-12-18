import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--role', required=True)
args = parser.parse_args()
root = Path('/workspace')
marker = root / '.swfactory-worker' / f'{args.role}.txt'
marker.parent.mkdir(exist_ok=True)
marker.write_text(f'Local contract harness revision 2 completed the {args.role} story.\n', encoding='utf-8')
print(f'{{"status":"succeeded","role":"{args.role}","marker":"{marker}"}}')

