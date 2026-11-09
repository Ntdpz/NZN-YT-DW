"""Build-host inspection/provisioning only. No mobile updater; no candidate release approval.

Inspect ALL nested ELF payloads, not only top-level .so launchers. SHA pins are
integrity evidence from reviewed artifacts, not publisher signature verification.
"""
from pathlib import Path, PurePosixPath
import argparse, hashlib, io, json, re, shutil, stat, struct, subprocess, urllib.request, zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
REVISION = 'd725d5c9a18c3a99a13ee0308bf78275dc310760'
BASE = f'https://raw.githubusercontent.com/yausername/youtubedl-android/{REVISION}/'
YTDLP_URL = 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.08.19/yt-dlp'
YTDLP_SHA = '1fa6733c37ea6fb51c99ad8fe785e7b7e5f3246c9b980230329d4fb72ed8d4d6'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def elf(data):
    if not data.startswith(b'\x7fELF'):
        return None
    if data[4:6] != b'\x02\x01':
        raise ValueError('Expected ELF64 little endian')
    machine = struct.unpack_from('<H', data, 18)[0]
    offset = struct.unpack_from('<Q', data, 32)[0]
    size, count = struct.unpack_from('<HH', data, 54)
    segments = []
    for i in range(count):
        p = struct.unpack_from('<IIQQQQQQ', data, offset + i * size)
        if p[0] == 1:
            segments.append({'offset': p[2], 'vaddr': p[3], 'align': p[7]})
    compatible = bool(segments) and all(p['align'] >= 16384 and (p['vaddr'] - p['offset']) % 16384 == 0 for p in segments)
    return {'machine': machine, 'load_segments': segments, 'static_16k': compatible}

def validate_member(name):
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name:
        raise ValueError(f'Unsafe archive member: {name}')

def inspect(path, data):
    record = {'path': path, 'sha256': sha(data), 'bytes': len(data), 'elf': []}
    if zipfile.is_zipfile(io.BytesIO(data)):
        z = zipfile.ZipFile(io.BytesIO(data))
        links = {}
        for entry in z.infolist():
            validate_member(entry.filename)
            payload = z.read(entry)
            if stat.S_ISLNK(entry.external_attr >> 16):
                target = payload.decode('utf-8')
                validate_member(target)
                resolved = str(PurePosixPath(entry.filename).parent / target)
                if resolved not in z.namelist():
                    raise ValueError('Link target not in pinned archive')
                links[entry.filename] = target
            elif (result := elf(payload)):
                record['elf'].append(dict(path=entry.filename, sha256=sha(payload), **result))
        record['symlinks'] = links
        record['python_directories'] = sorted({n.split('/')[2] for n in z.namelist() if n.startswith('usr/lib/python')})
    elif (result := elf(data)):
        record['elf'].append(dict(path=path, sha256=sha(data), **result))
    if path.endswith('libqjs.so'):
        record['version_string'] = re.search(rb'QuickJS version [0-9-]+', data)[0].decode()
    if path.endswith(('libffmpeg.so', 'libffprobe.so')):
        strings = re.findall(rb'[ -~]{10,}', data)
        config = next((s.decode() for s in strings if s.startswith(b'--arch=')), '')
        record['configuration'] = config
        record['license_flags'] = [f for f in ['--enable-gpl', '--enable-version3', '--enable-nonfree'] if f in config]
    return record

def init_audit(checkout):
    actual = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
    if actual != REVISION:
        raise ValueError('Checkout is not the reviewed release revision')
    if subprocess.check_output(['git', '-C', str(checkout), 'status', '--porcelain']):
        raise ValueError('Audit requires a clean pinned upstream checkout')
    records = []
    for abi in ('arm64-v8a', 'x86_64'):
        for module, files in [('library', ['libpython.so', 'libpython.zip.so', 'libqjs.so']),
                              ('ffmpeg', ['libffmpeg.so', 'libffprobe.so', 'libffmpeg.zip.so'])]:
            for name in files:
                path = f'{module}/src/main/jniLibs/{abi}/{name}'
                record = inspect(path, (checkout / path).read_bytes())
                record.update(url=BASE + path, abi=abi, name=name)
                records.append(record)
    old = (checkout / 'library/src/main/res/raw/ytdlp').read_bytes()
    version = zipfile.ZipFile(io.BytesIO(old)).read('yt_dlp/version.py').decode()
    failures = [dict(abi=r['abi'], archive=r['name'], **e) for r in records for e in r['elf'] if not e['static_16k']]
    lock = {'schema_version': 1, 'candidate': 'youtubedl-android 0.18.1', 'source_revision': REVISION,
            'source_signature_verified': False, 'source_url': 'https://github.com/yausername/youtubedl-android/tree/' + REVISION,
            'bundled_ytdlp': re.search(r"__version__ = '([^']+)'", version)[1],
            'records': records, 'replacement_ytdlp': {'url': YTDLP_URL, 'sha256': YTDLP_SHA, 'version': '2026.08.19'},
            'static_16k_failures': failures, 'consumer_release_allowed': False,
            'unverified': ['native runtime versions on Android', 'FFmpeg exact patch version and corresponding source',
                           'complete transitive license/source notices', 'network containment', 'ARM64 device behavior']}
    (ROOT / 'toolchain-candidate.json').write_text(json.dumps(lock, indent=2) + '\n', encoding='utf-8')
    print(f'Inspected {sum(len(r["elf"]) for r in records)} ELF files; {len(failures)} failed static 16 KB gate. Consumer release BLOCKED.')

def fetch(url, expected, destination, source=None):
    data = source.read_bytes() if source and source.is_file() else urllib.request.urlopen(url, timeout=90).read()
    if sha(data) != expected:
        raise ValueError(f'Checksum mismatch: {destination.name}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return data

def provision(abi, checkout=None):
    lock = json.loads((ROOT / 'toolchain-candidate.json').read_text())
    assets = ROOT / 'app/src/main/assets/tools'
    manifest = {'abi': abi, 'archives': {}, 'executables': {}, 'consumer_release_allowed': False}
    for r in lock['records']:
        if r['abi'] != abi:
            continue
        destination = ROOT / 'app/src/main/jniLibs' / abi / r['name']
        if '.zip.' in r['name']:
            # Keep archives out of jniLibs: ZIP disguised as ELF should not reach the native loader.
            destination = assets / r['name']
            manifest['archives'][r['name']] = {'sha256': r['sha256'], 'symlinks': r.get('symlinks', {})}
        else:
            manifest['executables'][r['name']] = r['sha256']
        fetch(r['url'], r['sha256'], destination, checkout / r['path'] if checkout else None)
    ytdlp = lock['replacement_ytdlp']
    data = fetch(ytdlp['url'], ytdlp['sha256'], assets / 'yt-dlp')
    z = zipfile.ZipFile(io.BytesIO(data))
    version = z.read('yt_dlp/version.py').decode()
    if "'2026.08.19'" not in version:
        raise ValueError('yt-dlp version mismatch')
    manifest['ytdlp_sha256'] = ytdlp['sha256']
    manifest['has_bundled_ejs'] = any(n.startswith('yt_dlp_ejs/') for n in z.namelist())
    manifest['static_16k_failures'] = [r for r in lock['static_16k_failures'] if r['abi'] == abi]
    (assets / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Provisioned pinned OFFLINE probe artifacts; EJS bundled:', manifest['has_bundled_ejs'])

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['init-audit', 'provision', 'gate'])
    p.add_argument('--checkout', type=Path)
    p.add_argument('--abi', choices=['arm64-v8a', 'x86_64'], default='arm64-v8a')
    a = p.parse_args()
    if a.action == 'init-audit': init_audit(a.checkout)
    elif a.action == 'provision': provision(a.abi, a.checkout)
    else:
        lock = json.loads((ROOT / 'toolchain-candidate.json').read_text())
        if not lock.get('consumer_release_allowed') or lock['static_16k_failures']:
            raise SystemExit('BLOCKED: see toolchain-candidate.json and docs/FEASIBILITY.md')
