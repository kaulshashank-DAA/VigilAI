"""Retrieve pinned public models; reject any mismatched download."""
import hashlib
import json
from pathlib import Path
import requests

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / 'ocr-models.json').read_text(encoding='utf-8'))
folder = root / 'data' / 'ocr-models'
folder.mkdir(parents=True, exist_ok=True)
for language, model in manifest['models'].items():
    target = folder / (language + '.traineddata')
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == model['sha256']:
        continue
    response = requests.get(model['url'], timeout=90)
    response.raise_for_status()
    content = response.content
    if len(content) != model['bytes'] or hashlib.sha256(content).hexdigest() != model['sha256']:
        raise ValueError(f'Model verification failed: {language}')
    pending = target.with_suffix('.pending')
    pending.write_bytes(content)
    pending.replace(target)
    print(language, 'verified')
