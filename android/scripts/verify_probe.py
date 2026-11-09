"""Check the actual built APK, including nested assets. Offline probe, never release approval."""
from pathlib import Path
import argparse, hashlib, io, json, re, subprocess, zipfile
from tools import elf
from ffmpegkit import relro, SHA

def verify(apk, sdk, java):
    z = zipfile.ZipFile(apk)
    manifest = json.loads(z.read('assets/tools/manifest.json'))
    aapt = sdk / 'build-tools/35.0.0/aapt.exe'
    badging = subprocess.check_output([str(aapt), 'dump', 'badging', str(apk)], text=True, encoding='utf-8')
    permissions = re.findall(r"uses-permission: name='([^']+)'", badging)
    assert set(permissions) == {'android.permission.INTERNET', 'android.permission.FOREGROUND_SERVICE',
        'android.permission.FOREGROUND_SERVICE_DATA_SYNC', 'android.permission.POST_NOTIFICATIONS',
        'th.ntdpz.ytdw.prototype.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION'}, permissions
    assert "sdkVersion:'29'" in badging
    assert "native-code: '" + manifest['abi'] + "'" in badging
    signed = subprocess.check_output([str(java), '-jar', str(sdk / 'build-tools/35.0.0/lib/apksigner.jar'),
                                     'verify', '--verbose', str(apk)], text=True)
    assert 'Verified using v2 scheme (APK Signature Scheme v2): true' in signed
    native, nested_failures = [], []
    for name in z.namelist():
        if name.startswith('lib/') and name.endswith('.so'):
            data = z.read(name)
            record = elf(data)
            assert record and record['static_16k'], name
            assert all(r['mapped_16k'] for r in relro(data)), name
            native.append(dict(path=name, **record))
    for name, info in manifest['archives'].items():
        data = z.read('assets/tools/' + name)
        assert hashlib.sha256(data).hexdigest() == info['sha256']
        archive = zipfile.ZipFile(io.BytesIO(data))
        for entry in archive.namelist():
            record = elf(archive.read(entry))
            if record and not record['static_16k']: nested_failures.append(entry)
    assert len(nested_failures) == len(manifest['static_16k_failures'])
    if 'ffmpegkit_sha256' in manifest:
        assert manifest['ffmpegkit_sha256'] == SHA
        assert not nested_failures
        assert 'assets/tools/libffmpeg.zip.so' not in z.namelist()
        assert not any(n.endswith(('/libffmpeg.so', '/libffprobe.so')) for n in z.namelist())
        for name, digest in manifest['media_native'].items():
            assert hashlib.sha256(z.read('lib/' + manifest['abi'] + '/' + name)).hexdigest() == digest
    for name, digest in manifest['executables'].items():
        assert hashlib.sha256(z.read('lib/' + manifest['abi'] + '/' + name)).hexdigest() == digest
    data = z.read('assets/tools/yt-dlp')
    assert hashlib.sha256(data).hexdigest() == manifest['ytdlp_sha256']
    yt = zipfile.ZipFile(io.BytesIO(data))
    assert "__version__ = '2026.08.19'" in yt.read('yt_dlp/version.py').decode()
    assert any(n.startswith('yt_dlp_ejs/') for n in yt.namelist())
    result = {'artifact': apk.name, 'bytes': apk.stat().st_size, 'sha256': hashlib.sha256(apk.read_bytes()).hexdigest(),
              'abi': manifest['abi'], 'min_sdk': 29, 'target_sdk': 34,
              'offline_probe_packaging': 'passed', 'permissions': permissions, 'signature': 'APK v2; debug signing only',
              'top_level_native': native, 'nested_16k_failures': nested_failures,
              'consumer_release': 'blocked', 'real_arm64_device_test': 'not performed'}
    apk.with_suffix('.verify.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['artifact', 'bytes', 'abi', 'offline_probe_packaging', 'consumer_release']}))

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('apk', type=Path)
    p.add_argument('--sdk', required=True, type=Path)
    p.add_argument('--java', required=True, type=Path)
    a = p.parse_args()
    verify(a.apk, a.sdk, a.java)
