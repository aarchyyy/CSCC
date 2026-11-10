"""Fetch only the exact contest weight; verify all files against its manifest.

Uses the platform's existing proxy configuration without printing credentials.
This script does not install packages or change any platform dependencies.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
import urllib.parse
import urllib.request

ROOT = Path('/root/audit_1107_20261110/remote_bundle')
MODEL = Path('/public/home/xdzs2026_b0113/models/Qwen2.5-1.5B-Instruct-989aa798')
MODEL.mkdir(parents=True, exist_ok=True)
manifest = json.loads((ROOT / 'official_code/config/model_integrity.json').read_text())
origin = json.loads((ROOT / 'official_code/config/model_origin.json').read_text())


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


for record in manifest['files']:
    local = ROOT / 'model_metadata' / record['name']
    target = MODEL / record['name']
    if target.exists():
        if target.stat().st_size != record['size'] or sha(target) != record['sha256']:
            raise ValueError('Existing model file differs: ' + record['name'])
    elif local.exists():
        shutil.copy2(local, target)

proxy = os.environ.get('https_proxy') or os.environ.get('http_proxy')
proxy_file = Path('/public/home/xdzs2026_b0113/.ai_user_info/ai_proxy')
if not proxy and proxy_file.exists():
    text = proxy_file.read_text()
    direct = re.search(r'https?_proxy\s*=\s*[\'"]?(http[^\s\'";]+)', text)
    if direct:
        proxy = direct.group(1)
    else:
        user = re.search(r'用户名\s*[:：]\s*(\S+)', text)
        password = re.search(r'密码\s*[:：]\s*(\S+)', text)
        host = re.search(r'(?:代理服务器IP端口|代理服务器|IP端口)\s*[:：]\s*([\d.]+:\d+)', text)
        if user and password and host:
            proxy = 'http://' + urllib.parse.quote(user.group(1), safe='') + ':' + urllib.parse.quote(password.group(1), safe='') + '@' + host.group(1)

opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http': proxy, 'https': proxy}) if proxy else urllib.request.ProxyHandler())
weight = next(record for record in manifest['files'] if record['name'] == 'model.safetensors')
target = MODEL / weight['name']
if not target.exists():
    url = os.environ.get('CONTEST_WEIGHT_URL') or f"https://huggingface.co/{origin['model_id']}/resolve/{origin['revision']}/{weight['name']}?download=true"
    partial = target.with_suffix('.safetensors.part')
    if partial.exists():
        raise FileExistsError('Partial file already exists; inspect before retrying')
    started = time.monotonic()
    size = 0
    next_notice = 0
    print(json.dumps({'stage': 'download', 'model': origin['model_id'], 'revision': origin['revision'], 'source_url': url, 'proxy_used': bool(proxy)}, ensure_ascii=False), flush=True)
    with opener.open(url, timeout=60) as response, partial.open('xb') as stream:
        for block in iter(lambda: response.read(8 * 1024 * 1024), b''):
            stream.write(block)
            size += len(block)
            if size >= next_notice:
                print(json.dumps({'received_bytes': size, 'expected_bytes': weight['size'], 'elapsed_s': round(time.monotonic() - started, 2)}), flush=True)
                next_notice = size + 256 * 1024 * 1024
    if size != weight['size'] or sha(partial) != weight['sha256']:
        raise ValueError('Downloaded weight differs from contest SHA256/size')
    partial.rename(target)

verified = []
for record in manifest['files']:
    path = MODEL / record['name']
    actual = sha(path)
    if path.stat().st_size != record['size'] or actual != record['sha256']:
        raise ValueError('Integrity failure: ' + record['name'])
    verified.append({'name': record['name'], 'sha256': actual, 'size': path.stat().st_size})
result = {'status': 'EXACT_MODEL_VERIFIED', 'model_path': str(MODEL), 'revision': origin['revision'], 'files': verified}
(ROOT / 'model-verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(result, ensure_ascii=False), flush=True)
