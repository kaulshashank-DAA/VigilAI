"""Local operator setup; passwords never enter arguments, files or logs."""
import getpass,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vigil.auth import configured,set_password

old=getpass.getpass('Current VigilAI password: ') if configured() else None
password=getpass.getpass('New local password (12-256 characters): ')
confirmation=getpass.getpass('Confirm new password: ')
if password!=confirmation:raise SystemExit('Passwords did not match; no changes made.')
try:set_password(password,old)
except ValueError as e:raise SystemExit(str(e))
print('Local password protection is enabled. Reload VigilAI to sign in. Active files on disk remain unencrypted.')
