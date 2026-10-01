"""Install checksum-pinned Windows tools; keep the shared FFmpeg DLL set."""
from pathlib import Path
import hashlib, json, shutil, subprocess, urllib.request, zipfile

ROOT = Path(__file__).resolve().parents[2]
LOCK = json.loads((ROOT/'vendor/dependencies.json').read_text(encoding='utf-8'))
TOOLS = ROOT/'vendor/tools'
CACHE = ROOT/'build/dependency-download'
FLAGS = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4*1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def download(source, name):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE/name
    if not path.exists() or digest(path) != source['sha256']:
        request = urllib.request.Request(source['url'], headers={'User-Agent':'YT-DW-build'})
        with urllib.request.urlopen(request, timeout=60) as response, path.open('wb') as stream:
            shutil.copyfileobj(response, stream)
    if digest(path) != source['sha256']: raise RuntimeError('Checksum mismatch: '+name)
    return path

def main():
    TOOLS.mkdir(parents=True, exist_ok=True)
    missing = {name for name, value in LOCK['files'].items() if not (TOOLS/name).is_file() or digest(TOOLS/name) != value}
    if not missing:
        print('Bundled tools match vendor/dependencies.json.'); return
    sources = LOCK['sources']
    if 'yt-dlp.exe' in missing:
        shutil.copy2(download(sources['yt-dlp'], 'yt-dlp.exe'), TOOLS/'yt-dlp.exe')
    if 'deno.exe' in missing:
        archive = download(sources['deno'], 'deno.zip')
        with zipfile.ZipFile(archive) as z, z.open('deno.exe') as stream, (TOOLS/'deno.exe').open('wb') as target:
            shutil.copyfileobj(stream, target)
    if missing - {'yt-dlp.exe','deno.exe'}:
        archive = download(sources['ffmpeg'], 'ffmpeg-shared.7z')
        extractor = download(sources['7zr'], '7zr.exe')
        destination = CACHE/'verified-ffmpeg'
        subprocess.run([str(extractor), 'x', str(archive), '-o'+str(destination), '-y'], check=True, creationflags=FLAGS)
        package = destination/'ffmpeg-8.1.2-full_build-shared'
        for p in (package/'bin').iterdir():
            if p.name in LOCK['files']: shutil.copy2(p, TOOLS/p.name)
        for name in ('LICENSE','README.txt'):
            shutil.copy2(package/name, TOOLS/'licenses'/name)
    for name, expected in LOCK['files'].items():
        if digest(TOOLS/name) != expected: raise RuntimeError('Installed file mismatch: '+name)
    print('Verified native tools installed.')

if __name__ == '__main__': main()
