"""Activate one already signed, staged, and archived EPhone version at the existing origin."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.request import Request, urlopen

ORIGIN = 'https://www.4iniubi.cyou/downloads/guardian/'

def digest(stream):
    return hashlib.file_digest(stream, 'sha256').hexdigest()

def activate(root, backups, candidate, previous_hash):
    root, backups = root.resolve(), backups.resolve()
    if backups == root or root in backups.parents or backups.stat().st_mode & 0o077:
        raise ValueError('Use an existing private backup directory outside the served directory')
    fd = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = root / 'latest.json'
        old = manifest.read_bytes()
        previous = json.loads(old)
        data = candidate.read_bytes()
        item = json.loads(data)
        sha, version = item['sha256'], item['version_name']
        if not re.fullmatch(r'[a-f0-9]{64}', sha) or not re.fullmatch(r'[0-9.]+-ephone[.][0-9]+', version):
            raise ValueError('Invalid immutable version or digest')
        if previous['sha256'] != previous_hash or item['version_code'] <= previous['version_code']:
            raise RuntimeError('Live release changed or candidate is older')
        name = f'guardian-{version}-{sha[:12]}.apk'
        url = ORIGIN + name
        stage = root / name
        if item['apk_url'] != url or stage.is_symlink() or not stage.is_file():
            raise RuntimeError('Candidate must match the immutable staged APK')
        with stage.open('rb') as apk:
            size = os.fstat(apk.fileno()).st_size
            if size <= 0 or size > 256 * 1024**2 or digest(apk) != sha:
                raise RuntimeError('Staged APK size or hash mismatch')
            apk.seek(4096)
            sample = apk.read(1024)
        with tempfile.TemporaryDirectory(dir=backups) as private:
            held = Path(private) / name
            os.link(stage, held)
            stage.unlink()
            try:
                with urlopen(url, timeout=45) as response:
                    if response.status != 200 or response.headers.get('X-EPhone-Archive') != 'github-release' or digest(response) != sha:
                        raise RuntimeError('Stable URL did not return the verified GitHub asset')
                req = Request(url, headers={'Range': 'bytes=4096-5119'})
                with urlopen(req, timeout=45) as response:
                    if response.status != 206 or response.read(1025) != sample:
                        raise RuntimeError('Stable URL resume verification failed')
                if manifest.read_bytes() != old:
                    raise RuntimeError('Manifest changed during verification')
                snapshot = backups / ('latest-' + hashlib.sha256(old).hexdigest() + '.json')
                if not snapshot.exists():
                    with snapshot.open('xb') as f:
                        f.write(old)
                        f.flush()
                        os.fsync(f.fileno())
                if snapshot.read_bytes() != old:
                    raise RuntimeError('Cannot verify rollback manifest')
                with tempfile.NamedTemporaryFile(dir=root, delete=False) as f:
                    tmp = Path(f.name)
                    try:
                        f.write(data)
                        f.flush()
                        os.fsync(f.fileno())
                        os.fchmod(f.fileno(), 0o644)
                        os.replace(tmp, manifest)
                    finally:
                        tmp.unlink(missing_ok=True)
            except BaseException:
                if not stage.exists():
                    os.link(held, stage)
                raise
    finally:
        os.close(fd)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('origin-root', 'private-backups', 'candidate'):
        parser.add_argument('--'+key, type=Path, required=True)
    parser.add_argument('--expected-current-sha', required=True)
    args = parser.parse_args()
    activate(args.origin_root, args.private_backups, args.candidate, args.expected_current_sha)
