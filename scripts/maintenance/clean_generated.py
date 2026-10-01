"""Remove known obsolete generated outputs; never delete user folders.

Defaults to a dry run. Run after verification, with no build in progress.
The current release, compiler, native tools, development environment and all
user-data backups are retained. Old single-file apps lose only their executable.
"""
from pathlib import Path
import argparse, hashlib, json, shutil

ROOT = Path(__file__).resolve().parents[2]
DIRECTORIES = ['build/YT-DW', 'build/release', 'build/release-smoke',
               'build/dependency-download', 'build/single', 'tests/artifacts',
               'dist/release', 'dist/single-3.2.0']
FILES = ['YT-DW.spec', 'dist/single/YT-DW.exe', 'dist/single-3.1.1/YT-DW.exe']
PROTECTED = ['data', 'Downloads', 'dist/YT-DW/data', 'dist/YT-DW/Downloads',
             'dist/single/data', 'dist/single/Downloads', 'dist/single-3.1.1/data']

def protected_files():
    result = {}
    for name in PROTECTED:
        folder = ROOT/name
        if not folder.exists(): continue
        for p in folder.rglob('*'):
            if p.is_file(): result[p.relative_to(ROOT).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result

def main(apply=False):
    before = protected_files()
    # Completed disposable isolated verification folders from older releases.
    candidates = [ROOT/name for name in DIRECTORIES+FILES]
    candidates += [p for p in (ROOT/'build').glob('release-verify-*') if (p/'result.json').exists()]
    candidates += [ROOT/name for name in ('packaging', 'tools', '__pycache__') if (ROOT/name).exists() and not any((ROOT/name).iterdir())]
    removed = []
    for p in candidates:
        if not p.exists(): continue
        target = p.resolve()
        if not target.is_relative_to(ROOT) or target == ROOT or p.is_symlink():
            raise RuntimeError('Unsafe cleanup target: '+str(p))
        if p.is_dir() and p.parent == ROOT/'dist' and any((p/n).exists() for n in ('data','Downloads')):
            raise RuntimeError('User folders found in output: '+str(p))
        if any(target == (ROOT/n).resolve() or target.is_relative_to((ROOT/n).resolve()) for n in PROTECTED):
            raise RuntimeError('Protected user folder: '+str(p))
        size = sum(f.stat().st_size for f in p.rglob('*') if f.is_file()) if p.is_dir() else p.stat().st_size
        removed.append({'path':p.relative_to(ROOT).as_posix(),'bytes':size})
        if apply:
            if p.is_dir(): shutil.rmtree(p)
            else: p.unlink()
    if apply and before != protected_files(): raise RuntimeError('User-file preservation check failed')
    report = {'applied':apply, 'removed':removed, 'total_bytes':sum(p['bytes'] for p in removed), 'user_files_preserved':True, 'protected_file_count':len(before)}
    output = ROOT/'build/cleanup-report.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    main(parser.parse_args().apply)
