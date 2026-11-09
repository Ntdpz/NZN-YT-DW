"""Host-only pinned AAR provisioning. Keeps the failed historical bundle untouched."""
from pathlib import Path
import argparse, io, json, struct, zipfile
from tools import ROOT, REPO, fetch, elf, sha

URL = 'https://github.com/ffmpegkit-maintained/ffmpeg/releases/download/v7.1.7-lts-android/ffmpeg-kit-full-gpl-7.1.7-arm64-v8a-x86_64.aar'
SHA = '07ebecf09e6adf1bec3b6ba589220b641919617a14be171be0e628f4b7aef88c'
REV = '093636898e2c8db3afc04d5cbec6e4d5fd629269'

def relro(data):
    offset = struct.unpack_from('<Q', data, 32)[0]
    size, count = struct.unpack_from('<HH', data, 54)
    headers = [struct.unpack_from('<IIQQQQQQ', data, offset + i * size) for i in range(count)]
    loads = [p for p in headers if p[0] == 1]
    ranges = []
    for p in headers:
        if p[0] != 0x6474e552:
            continue
        start, end = p[3] // 16384 * 16384, (p[3] + p[6] + 16383) // 16384 * 16384
        ranges.append({'start': start, 'end': end, 'mapped_16k': any(
            start >= q[3] // 16384 * 16384 and end <= (q[3] + q[6] + 16383) // 16384 * 16384 for q in loads)})
    return ranges

def provision(abi):
    artifact = REPO / 'build/android-audit/ffmpegkit-7.1.7/full-gpl.aar'
    data = fetch(URL, SHA, artifact, artifact)
    z = zipfile.ZipFile(io.BytesIO(data))
    native = []
    for name in z.namelist():
        if name.startswith('jni/') and name.endswith('.so'):
            payload = z.read(name)
            record = elf(payload)
            assert record and record['static_16k'], name
            ranges = relro(payload)
            assert all(r['mapped_16k'] for r in ranges), name
            native.append(dict(path=name, sha256=sha(payload), relro=ranges, **record))
    assert len(native) == 20
    assert {n.split('/')[1] for n in z.namelist() if n.endswith('.so')} == {'arm64-v8a', 'x86_64'}
    lock = {'candidate': 'FFmpegKit maintained full-gpl 7.1.7', 'url': URL, 'sha256': SHA,
            'source_revision': REV, 'native': native, 'license': 'GPL-3.0; bundled third-party notices',
            'source_notice': z.read('res/raw/source.txt').decode(), 'consumer_release_allowed': False,
            'unverified': ['complete corresponding-source delivery; stale arthenica source notice',
                           'real ARM64 device execution', 'yt-dlp CLI postprocessing integration']}
    (ROOT / 'ffmpegkit-candidate.json').write_text(json.dumps(lock, indent=2) + '\n')
    old = json.loads((ROOT / 'toolchain-candidate.json').read_text())
    base = ROOT / 'app/src/probe'
    assets = base / 'assets/tools'
    manifest = {'abi': abi, 'archives': {}, 'executables': {}, 'static_16k_failures': [],
                'ffmpegkit_sha256': SHA, 'media_backend': lock['candidate'], 'consumer_release_allowed': False}
    for r in old['records']:
        if r['abi'] != abi or not r['name'].startswith(('libpython', 'libqjs')): continue
        assert all(e['static_16k'] for e in r['elf'])
        dest = base / 'jniLibs' / abi / r['name']
        if '.zip.' in r['name']:
            dest = assets / r['name']
            manifest['archives'][r['name']] = {'sha256': r['sha256'], 'symlinks': r.get('symlinks', {})}
        else: manifest['executables'][r['name']] = r['sha256']
        fetch(r['url'], r['sha256'], dest, REPO / 'build/android-audit/youtubedl-android' / r['path'])
    yt = old['replacement_ytdlp']
    fetch(yt['url'], yt['sha256'], assets / 'yt-dlp', ROOT / 'app/src/main/assets/tools/yt-dlp')
    manifest['ytdlp_sha256'] = yt['sha256']
    manifest['has_bundled_ejs'] = True
    manifest['media_native'] = {r['path'].split('/')[-1]: r['sha256'] for r in native if r['path'].split('/')[1] == abi}
    (assets / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Pinned AAR verified: 20 native files pass LOAD/RELRO static checks; provisioned {abi}')

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--abi', choices=['arm64-v8a', 'x86_64'], default='arm64-v8a')
    provision(p.parse_args().abi)
