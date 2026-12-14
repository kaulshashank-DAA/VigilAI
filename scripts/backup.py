"""Password is prompted privately and never supplied as a command-line argument."""
import argparse,getpass,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vigil.backup import create,restore

parser=argparse.ArgumentParser(description='Encrypted VigilAI backup and isolated recovery')
parser.add_argument('operation',choices=['create','restore'])
parser.add_argument('path',type=Path,help='Backup output path or existing encrypted backup')
parser.add_argument('--destination',type=Path,help='New recovery directory; never the active data directory')
args=parser.parse_args()
password=getpass.getpass('Backup password (at least 12 characters): ')
if args.operation=='create':
    if password!=getpass.getpass('Confirm backup password: '):parser.error('Passwords do not match')
    print(create(password,args.path))
else:
    if not args.destination:parser.error('--destination is required for recovery')
    print(restore(args.path,password,args.destination))
