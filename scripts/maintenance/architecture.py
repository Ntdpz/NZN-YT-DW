"""Render reviewed Archify specifications or check their source freshness.

No diagram is inferred from a hash: maintainers must review the actual behavior.
The dependency-free check also validates the Git index in the pre-commit hook.
"""
from pathlib import Path
import argparse, fnmatch, hashlib, json, os, subprocess, sys

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = 'docs/architecture/manifest.json'
DIAGRAMS = [('architecture', 'system.architecture.json', 'system.html'),
            ('workflow', 'download.workflow.json', 'download.html'),
            ('architecture', 'android.architecture.json', 'android.html')]
PATTERNS = ['src/**/*.py', 'assets/ui/*.js', 'assets/ui/*.css', 'assets/ui/index.html',
            'assets/ui/player.html', 'assets/ui/icon.svg', 'assets/ui/app.ico', 'assets/tokens.css', 'scripts/build/*',
            'scripts/dev/*.py', 'scripts/maintenance/*.py', '.githooks/pre-commit',
            '.github/workflows/*.yml', 'pyproject.toml', 'run.py', 'Setup.ps1', 'vendor/*dependencies.json',
            'android/*.kts', 'android/gradle.properties', 'android/gradle/wrapper/*',
            'android/gradlew', 'android/gradlew.bat', 'android/toolchain-candidate.json', 'android/ffmpegkit-candidate.json',
            'android/scripts/*.py', 'android/core/src/**/*.kt', 'android/app/src/main/java/**/*.kt',
            'android/app/src/main/AndroidManifest.xml']

def relevant(name):
    return '__pycache__' not in name and any(fnmatch.fnmatch(name, pat) for pat in PATTERNS)

def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)

def content(name, staged=False):
    return git('show', ':'+name) if staged else (ROOT/name).read_bytes()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def sources(staged=False):
    paths = git('ls-files', '-z').decode().split('\0') if staged else [p.relative_to(ROOT).as_posix() for p in (ROOT/'src').rglob('*.py')]
    if not staged:
        for directory in ('assets', 'scripts', 'vendor', '.githooks', '.github/workflows'):
            paths += [p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*') if p.is_file()]
        for directory in ('android/core/src', 'android/app/src/main/java', 'android/scripts', 'android/gradle/wrapper'):
            paths += [p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*') if p.is_file()]
        paths += [p.relative_to(ROOT).as_posix() for p in (ROOT/'android').glob('*') if p.is_file()]
        paths += ['android/core/build.gradle.kts', 'android/app/build.gradle.kts', 'android/app/src/main/AndroidManifest.xml']
        paths += ['pyproject.toml', 'run.py', 'Setup.ps1']
    hashes = {}
    for name in sorted(set(paths)):
        if relevant(name):
            data = content(name, staged)
            hashes[name] = sha(data if name.endswith('.ico') else data.replace(b"\r\n", b"\n"))
    return hashes

def update():
    home = Path(os.environ.get('ARCHIFY_HOME', Path.home()/'.codex/skills/archify'))
    cli = home/'bin/archify.mjs'
    if not cli.is_file():
        raise RuntimeError('Install Archify or set ARCHIFY_HOME to its skill directory.')
    artifacts = {}
    for kind, spec, html in DIAGRAMS:
        base = ROOT/'docs/architecture'
        # Match .gitattributes before binding byte-exact delivery hashes. Windows
        # editors and Python write_text can otherwise reintroduce CRLF in JSON.
        path = base/spec
        path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n'))
        for command, arguments in [('validate', [kind, str(base/spec)]), ('deliver', [kind, str(base/spec), str(base/html)])]:
            result = subprocess.run(['node', str(cli), command, *arguments, '--quality', 'showcase', '--json'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
            receipt = json.loads(result.stdout)
            if result.returncode or not receipt.get('ok'):
                print(result.stdout); print(result.stderr)
                raise RuntimeError(f'Archify {command} failed: {spec}')
            (base/(html+'.'+command+'.json')).write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        for name in (spec, html):
            path = 'docs/architecture/'+name
            artifacts[path] = sha(content(path))
    (ROOT/MANIFEST).write_text(json.dumps({'schema_version': 1, 'sources': sources(), 'artifacts': artifacts}, indent=2)+'\n', encoding='utf-8')
    print('Archify validated and delivered. Freshness manifest updated; inspect the HTML.')

def check(staged=False):
    saved = json.loads(content(MANIFEST, staged))
    current = sources(staged)
    changed = sorted(name for name in set(current)|set(saved['sources']) if current.get(name) != saved['sources'].get(name))
    for name, digest in saved['artifacts'].items():
        try:
            if sha(content(name, staged)) != digest: changed.append(name)
        except (OSError, subprocess.CalledProcessError): changed.append(name)
    if changed:
        print('Architecture is stale:\n'+'\n'.join(changed))
        print('Review both diagram specifications, run architecture.py update, then stage source + diagrams + manifest.')
        return 1
    print('Architecture matches '+('staged' if staged else 'working-tree')+' source and delivered HTML.')
    return 0

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['update', 'check'])
    parser.add_argument('--staged', action='store_true')
    args = parser.parse_args()
    try:
        if args.action == 'update': update()
        else: sys.exit(check(args.staged))
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr); sys.exit(1)
