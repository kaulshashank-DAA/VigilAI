"""Package the compiled app and Git-indexed source; never archive the workspace wholesale."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

root = Path(__file__).resolve().parents[1]
release = root / 'releases'
release.mkdir(exist_ok=True)
binary = root / 'dist' / 'VigilAI'
if not (binary / 'VigilAI.exe').is_file():
    raise SystemExit('Build the Windows executable first')
result = subprocess.run(['git','ls-files','-z'],cwd=root,capture_output=True,check=True)
sources = [Path(p) for p in result.stdout.decode('utf-8').split('\0') if p]
if not sources:
    raise SystemExit('Stage reviewed source files before packaging')
for path in sources:
    if path.parts[0] in {'data','tmp','dist','build','releases','.venv','.git','backups','recovered'} or path.name.startswith('.env'):
        raise SystemExit('Private or generated path in Git index: ' + str(path))
with zipfile.ZipFile(release / 'VigilAI-source.zip','w',zipfile.ZIP_DEFLATED) as archive:
    for path in sources:
        archive.write(root / path, path.as_posix())
installers=sorted(release.glob('VigilAI-Setup-*-x64.exe'))
names=['VigilAI-source.zip']
if installers:
    names.append(installers[-1].name)
else:
    with zipfile.ZipFile(release / 'VigilAI-Windows-x64.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for path in binary.rglob('*'):
            if path.is_file():
                archive.write(path,path.relative_to(root).as_posix())
        for name in ('Install-Windows.ps1','WINDOWS.md'):
            archive.write(root / name,name)
    names.append('VigilAI-Windows-x64.zip')
manifest = {}
for name in names:
    path = release / name
    with path.open('rb') as stream:
        manifest[name] = {'bytes':path.stat().st_size,'sha256':hashlib.file_digest(stream,'sha256').hexdigest()}
(release / 'SHA256.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(json.dumps(manifest,indent=2))
