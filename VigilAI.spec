# Build with: .venv\Scripts\python -m PyInstaller --noconfirm VigilAI.spec
from pathlib import Path
import hashlib
import json
from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH)
models = root / 'data' / 'ocr-models'
if not (models / 'eng.traineddata').is_file():
    raise RuntimeError('Install the OCR language models before building; see WINDOWS.md')
datas = [(str(root / 'web'), 'web')]
for language, metadata in json.loads((root / 'ocr-models.json').read_text())['models'].items():
    path = models / (language + '.traineddata')
    if hashlib.sha256(path.read_bytes()).hexdigest() != metadata['sha256']:
        raise RuntimeError('OCR model hash mismatch: ' + language)
    datas.append((str(path), 'data/ocr-models'))
datas += collect_data_files('pymupdf')
a = Analysis(['desktop.py'], pathex=[str(root)], binaries=[], datas=datas,
             hiddenimports=['uvicorn.logging', 'uvicorn.loops.auto', 'uvicorn.protocols.http.auto',
                            'uvicorn.protocols.http.h11_impl', 'uvicorn.protocols.websockets.auto',
                            'uvicorn.lifespan.on', 'scripts.import_priority',
                            'scripts.import_accountability', 'scripts.seed_precedents'],
             excludes=['pytest', 'pymupdf4llm', 'pymupdf_layout', 'onnxruntime'],
             noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='VigilAI',
          debug=False, bootloader_ignore_signals=False, strip=False, upx=False, console=True)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='VigilAI')
