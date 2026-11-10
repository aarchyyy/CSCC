"""Resume the designated immutable contest weight with four validated ranges.

Run only after stopping the previous sequential producer yourself:
    python3 fetch_designated_weight_parallel.py --producer-stopped

Uses only Python's standard library. Never kills processes, changes dependencies,
prints proxy credentials, or prints redirect URLs. Both fetch scripts must be
placed in the same directory. A .part length is never used as completion evidence
after the first checkpoint has been created.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

CHUNK_BYTES = 128 * 1024 * 1024
READ_BYTES = 4 * 1024 * 1024
MAX_WORKERS = 4
MAX_ATTEMPTS = 4
_thread_local = threading.local()


class DownloadError(RuntimeError):
    """An error whose message was generated here and contains no secrets."""


def notice(**fields):
    print(json.dumps(fields, ensure_ascii=False), flush=True)


def fsync_directory(path):
    descriptor = os.open(str(path), os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_checkpoint(path, value):
    temporary = path.with_name(path.name + f'.{os.getpid()}.tmp')
    try:
        with temporary.open('x', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        fsync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def hash_range(descriptor, start, length):
    digest = hashlib.sha256()
    offset, remaining = start, length
    while remaining:
        block = os.pread(descriptor, min(READ_BYTES, remaining), offset)
        if not block:
            raise DownloadError('Part file is shorter than a recorded completed range')
        digest.update(block)
        offset += len(block)
        remaining -= len(block)
    return digest.hexdigest()


def pwrite_all(descriptor, data, offset):
    pending = memoryview(data)
    while pending:
        count = os.pwrite(descriptor, pending, offset)
        if count <= 0:
            raise DownloadError('pwrite made no progress')
        pending = pending[count:]
        offset += count


def ensure_no_other_writer(path):
    """Read /proc descriptor metadata only; never inspect command lines/tokens."""
    if not Path('/proc/self/fd').is_dir():
        raise DownloadError('Linux /proc is required to check the old producer')
    target_stat = path.stat()
    for process in Path('/proc').iterdir():
        if not process.name.isdigit() or int(process.name) == os.getpid():
            continue
        try:
            descriptors = list((process / 'fd').iterdir())
        except FileNotFoundError:
            continue
        except PermissionError:
            # Other users' unrelated descriptors are inaccessible on some hosts.
            continue
        for descriptor in descriptors:
            try:
                other_stat = descriptor.stat()
                if (other_stat.st_dev, other_stat.st_ino) != (target_stat.st_dev, target_stat.st_ino):
                    continue
                information = (process / 'fdinfo' / descriptor.name).read_text()
            except FileNotFoundError:
                continue
            except PermissionError:
                raise DownloadError('A matching descriptor cannot be checked for write access')
            match = re.search(r'^flags:\s*([0-7]+)\s*$', information, re.MULTILINE)
            if not match:
                raise DownloadError('Cannot parse a matching descriptor access mode')
            if int(match.group(1), 8) & os.O_ACCMODE != os.O_RDONLY:
                raise DownloadError('Another process still has the part file open for writing')


def get_opener(proxy):
    if not hasattr(_thread_local, 'opener'):
        handler = (urllib.request.ProxyHandler({'http': proxy, 'https': proxy})
                   if proxy else urllib.request.ProxyHandler())
        _thread_local.opener = urllib.request.build_opener(handler)
    return _thread_local.opener


def fetch_chunk(url, start, end, total, descriptor, proxy, stop):
    expected_size = end - start + 1
    for attempt in range(1, MAX_ATTEMPTS + 1):
        attempt_started = time.monotonic()
        if stop.is_set():
            raise DownloadError('Download stopped after another range failed')
        try:
            request = urllib.request.Request(url, headers={
                'Range': f'bytes={start}-{end}',
                'Accept-Encoding': 'identity',
                'User-Agent': 'contest-exact-weight-audit/1',
            })
            digest = hashlib.sha256()
            with get_opener(proxy).open(request, timeout=60) as response:
                if response.getcode() != 206:
                    raise DownloadError('Server did not honor the byte Range with HTTP 206')
                header = response.headers.get('Content-Range', '')
                matched = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', header.strip())
                if not matched or tuple(map(int, matched.groups())) != (start, end, total):
                    raise DownloadError('Content-Range differs from the requested exact interval')
                encoding = response.headers.get('Content-Encoding', 'identity').strip().lower()
                if encoding not in ('', 'identity'):
                    raise DownloadError('Compressed range responses are not accepted')
                length = response.headers.get('Content-Length')
                if length is not None and (not length.isdecimal() or int(length) != expected_size):
                    raise DownloadError('Range Content-Length differs from the requested size')
                offset = start
                while offset <= end:
                    if time.monotonic() - attempt_started > 180:
                        raise DownloadError('Range transfer exceeded the bounded attempt time')
                    if stop.is_set():
                        raise DownloadError('Download stopped after another range failed')
                    block = response.read(min(READ_BYTES, end + 1 - offset))
                    if not block:
                        raise DownloadError('Range response ended before its advertised endpoint')
                    if len(block) > end + 1 - offset:
                        raise DownloadError('Range response exceeded its advertised endpoint')
                    pwrite_all(descriptor, block, offset)
                    digest.update(block)
                    offset += len(block)
                if response.read(1):
                    raise DownloadError('Range response contains additional unexpected bytes')
            # A completed checkpoint is durable only after the corresponding data.
            os.fsync(descriptor)
            return {'start': start, 'end': end, 'sha256': digest.hexdigest()}
        except Exception as error:
            if attempt == MAX_ATTEMPTS or stop.is_set():
                if isinstance(error, DownloadError):
                    raise
                raise DownloadError('Range transfer failed after bounded retries') from None
            # Never include exception strings: proxies and redirects may embed secrets.
            notice(stage='range_retry', start=start, end=end, attempt=attempt,
                   error_type=type(error).__name__)
            time.sleep(min(2 ** (attempt - 1), 8))
    raise DownloadError('Unreachable range retry state')


def initialize_existing_fetcher():
    source_path = Path(__file__).with_name('fetch_designated_weight.py')
    source = source_path.read_text(encoding='utf-8')
    marker = '\nweight = next('
    if source.count(marker) != 1:
        raise DownloadError('Cannot identify the existing fetcher initialization boundary')
    # This performs its existing metadata validation/copying and proxy discovery,
    # stopping BEFORE its sequential weight download or verification output.
    prefix = source.split(marker, 1)[0]
    namespace = {'__name__': 'designated_weight_initialization', '__file__': str(source_path)}
    exec(compile(prefix, str(source_path), 'exec'), namespace)
    return namespace


def validated_source_url(origin, weight):
    expected_path = f"/{origin['model_id']}/resolve/{origin['revision']}/{weight['name']}"
    url = os.environ.get('CONTEST_WEIGHT_URL') or ('https://hf-mirror.com' + expected_path + '?download=true')
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != 'https' or parsed.hostname not in ('hf-mirror.com', 'huggingface.co')
            or parsed.username is not None or parsed.password is not None
            or parsed.port not in (None, 443) or parsed.path != expected_path
            or parsed.fragment):
        raise DownloadError('Weight source must name the exact designated immutable revision')
    return url


def load_or_create_checkpoint(checkpoint, descriptor, partial, weight, origin):
    identity = {'schema_version': 1, 'model_id': origin['model_id'], 'revision': origin['revision'],
                'filename': weight['name'], 'expected_size': weight['size'],
                'expected_sha256': weight['sha256'], 'chunk_bytes': CHUNK_BYTES}
    if checkpoint.exists():
        state = json.loads(checkpoint.read_text(encoding='utf-8'))
        if any(state.get(key) != value for key, value in identity.items()):
            raise DownloadError('Checkpoint identity differs from the designated model')
        prefix = state.get('prefix_bytes')
        if type(prefix) is not int or not 0 <= prefix <= weight['size']:
            raise DownloadError('Checkpoint prefix length is invalid')
        if not isinstance(state.get('completed'), list):
            raise DownloadError('Checkpoint completed-ranges list is invalid')
        if hash_range(descriptor, 0, prefix) != state.get('prefix_sha256'):
            raise DownloadError('Previously downloaded sequential prefix has changed')
    else:
        # This is the ONLY place where the stopped sequential producer's length
        # is accepted as a contiguous prefix; checkpoint first, expansion second.
        prefix = os.fstat(descriptor).st_size
        if prefix > weight['size']:
            raise DownloadError('Existing sequential prefix exceeds the designated weight size')
        state = {**identity, 'prefix_bytes': prefix,
                 'prefix_sha256': hash_range(descriptor, 0, prefix), 'completed': []}
        os.fsync(descriptor)
        write_checkpoint(checkpoint, state)
    ranges = [(start, min(start + CHUNK_BYTES, weight['size']) - 1)
              for start in range(prefix, weight['size'], CHUNK_BYTES)]
    expected_ranges = set(ranges)
    completed = set()
    for record in state['completed']:
        if not isinstance(record, dict) or type(record.get('start')) is not int or type(record.get('end')) is not int:
            raise DownloadError('Checkpoint contains a malformed completed range')
        interval = (record['start'], record['end'])
        if interval not in expected_ranges or interval in completed:
            raise DownloadError('Checkpoint contains an unexpected or duplicate completed range')
        if hash_range(descriptor, interval[0], interval[1] - interval[0] + 1) != record.get('sha256'):
            raise DownloadError('A previously completed range has changed')
        completed.add(interval)
    # Preallocation may create holes; ONLY the checkpoint determines completion.
    os.ftruncate(descriptor, weight['size'])
    return state, [interval for interval in ranges if interval not in completed]


def verify_all_files(manifest, model, weight_name, weight_path, sha):
    if len(manifest.get('files', [])) != 7:
        raise DownloadError('Expected the complete seven-file designated model manifest')
    verified = []
    for record in manifest['files']:
        name = record['name']
        if Path(name).name != name:
            raise DownloadError('Manifest contains an unsafe filename')
        path = weight_path if name == weight_name else model / name
        if not path.is_file() or path.stat().st_size != record['size']:
            raise DownloadError('Model file size verification failed: ' + name)
        actual = sha(path)
        if actual != record['sha256']:
            raise DownloadError('Model file SHA256 verification failed: ' + name)
        verified.append({'name': name, 'sha256': actual, 'size': record['size']})
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--producer-stopped', action='store_true',
                        help='Confirm you have already stopped the old sequential producer; no process is killed here')
    arguments = parser.parse_args()
    if not arguments.producer_stopped:
        raise DownloadError('Stop the sequential producer first, then pass --producer-stopped')
    namespace = initialize_existing_fetcher()
    manifest, origin = namespace['manifest'], namespace['origin']
    model, root, sha = namespace['MODEL'], namespace['ROOT'], namespace['sha']
    proxy = namespace.get('proxy')
    weights = [record for record in manifest['files'] if record['name'] == 'model.safetensors']
    if len(weights) != 1:
        raise DownloadError('Designated manifest must contain exactly one weight file')
    weight = weights[0]
    target = model / weight['name']
    partial = target.with_suffix('.safetensors.part')
    checkpoint = partial.with_name(partial.name + '.parallel.json')
    lock_path = partial.with_name(partial.name + '.parallel.lock')
    url = validated_source_url(origin, weight)
    started = time.monotonic()
    with lock_path.open('a+b') as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise DownloadError('Another parallel downloader holds the model lock') from None
        if target.exists():
            verified = verify_all_files(manifest, model, weight['name'], target, sha)
        else:
            if not partial.exists():
                with partial.open('xb'):
                    pass
            ensure_no_other_writer(partial)
            descriptor = os.open(str(partial), os.O_RDWR)
            stop = threading.Event()
            try:
                state, pending = load_or_create_checkpoint(checkpoint, descriptor, partial, weight, origin)
                completed_bytes = state['prefix_bytes'] + sum(item['end'] - item['start'] + 1 for item in state['completed'])
                notice(stage='parallel_resume', source_host=urllib.parse.urlsplit(url).hostname,
                       revision=origin['revision'], prefix_bytes=state['prefix_bytes'],
                       completed_bytes=completed_bytes, expected_bytes=weight['size'],
                       pending_chunks=len(pending), workers=min(MAX_WORKERS, len(pending)),
                       proxy_used=bool(proxy))
                with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                    futures = {executor.submit(fetch_chunk, url, start, end, weight['size'],
                                               descriptor, proxy, stop): (start, end)
                               for start, end in pending}
                    try:
                        for future in as_completed(futures):
                            record = future.result()
                            state['completed'].append(record)
                            state['completed'].sort(key=lambda entry: entry['start'])
                            write_checkpoint(checkpoint, state)
                            completed_bytes += record['end'] - record['start'] + 1
                            notice(stage='range_complete', start=record['start'], end=record['end'],
                                   completed_bytes=completed_bytes, expected_bytes=weight['size'],
                                   elapsed_s=round(time.monotonic() - started, 2))
                    except BaseException:
                        stop.set()
                        for future in futures:
                            future.cancel()
                        raise
                if completed_bytes != weight['size']:
                    raise DownloadError('Completed checkpoint coverage does not equal the designated size')
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            # Verify ALL seven original file hashes BEFORE promoting the weight.
            verified = verify_all_files(manifest, model, weight['name'], partial, sha)
            if target.exists():
                raise DownloadError('Final weight appeared concurrently; refusing to overwrite it')
            partial.rename(target)
            fsync_directory(model)
        result = {'status': 'EXACT_MODEL_VERIFIED', 'model_path': str(model),
                  'revision': origin['revision'], 'files': verified}
        write_checkpoint(root / 'model-verification.json', result)
        notice(**result)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        # Never stringify unknown errors: HTTP/proxy exceptions can contain
        # signed redirect URLs or credentials. Known messages are generated here.
        fields = {'stage': 'failed', 'error_type': type(error).__name__}
        if isinstance(error, DownloadError):
            fields['detail'] = str(error)
        notice(**fields)
        raise SystemExit(1)
