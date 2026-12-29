"""Build a per-user offline installer and a portable ZIP without installing build tools."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / 'build/windows/downloads'
DIST = ROOT / 'dist'
CONFIG = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))
VERSION = CONFIG['project']['version']
NAME = f'zero-doc-{VERSION}-windows-x64'
PYTHON = ('https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip',
          '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964')
INNO = ('https://api.nuget.org/v3-flatcontainer/tools.innosetup/6.7.3/tools.innosetup.6.7.3.nupkg',
        'f780898e402ff80612cc8d9fcb8c6e02932bd1cb4c900ffdaa31f9341cfb49f4')
CODEX_VERSION = '0.180.0'
CODEX_TAG = f'rust-v{CODEX_VERSION}'
CODEX = ('https://github.com/openai/codex/releases/download/'
         f'{CODEX_TAG}/codex-x86_64-pc-windows-msvc.exe',
         '1ced3037c27ab68bd7e53e7ef5801293fea743ec7474b6318d2788c8d0bbf9a2')
CODEX_NOTICES = {
    'LICENSE': 'd17f227e4df5da1600391338865ce0f3055211760a36688f816941d58232d8dc',
    'NOTICE': '9d71575ecfd9a843fc1677b0efb08053c6ba9fd686a0de1a6f5382fd3c220915',
}


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fetch(url, expected, filename=None):
    path = CACHE / (filename or url.rsplit('/', 1)[1])
    if not path.exists():
        print('Downloading', path.name, flush=True)
        with urlopen(url, timeout=90) as response, tempfile.NamedTemporaryFile(
                dir=CACHE, delete=False) as download:
            partial = Path(download.name)
            shutil.copyfileobj(response, download)
        if sha256(partial) != expected:
            raise ValueError(f'Unexpected download hash for {path.name}')
        partial.replace(path)
    if sha256(path) != expected:
        raise ValueError(f'Unexpected file hash for {path}')
    return path


def locked_wheels():
    lock = HERE / 'requirements.txt'
    expected = {line.split('--hash=sha256:')[1] for line in
                lock.read_text(encoding='ascii').splitlines() if line and not line.startswith('#')}
    def cached():
        return {sha256(file): file for file in CACHE.glob('*.whl')}
    wheels = cached()
    if not expected <= wheels.keys():
        subprocess.run([sys.executable, '-m', 'pip', '--isolated', '--disable-pip-version-check',
                        'download', '--only-binary=:all:', '--require-hashes', '--no-deps',
                        '--implementation', 'cp', '--python-version', '3.14', '--abi', 'cp314',
                        '--platform', 'win_amd64', '--dest', CACHE, '-r', lock], check=True)
        wheels = cached()
    return [wheels[digest] for digest in sorted(expected)]


def stage_runtime(runtime):
    with ZipFile(fetch(*PYTHON)) as archive:
        archive.extractall(runtime)
    # Use the runtime's site-packages (including pywin32.pth). The launcher and
    # both Office workers run isolated, without the user site or PYTHONPATH.
    (runtime / 'python314._pth').write_text('python314.zip\n.\nimport site\n', encoding='ascii')
    packages = runtime / 'Lib/site-packages'
    for wheel in locked_wheels():
        with ZipFile(wheel) as archive:
            for name in archive.namelist():
                # No post-install scripts or system changes.
                if '.data/' not in name and not name.lower().startswith((
                        'pythonwin/', 'win32comext/', 'adodbapi/', 'isapi/', 'win32/demos/',
                        'win32/test/', 'win32/scripts/', 'win32com/test/', 'win32com/demos/',
                        'pywin32.chm')):
                    archive.extract(name, packages)
    source = ROOT / 'src/zero_doc'
    data = CONFIG['tool']['setuptools']['package-data']['zero_doc']
    for pattern in ['*.py', 'renderers/*.py', *data]:
        for path in source.glob(pattern):
            target = runtime / 'zero_doc' / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    for path in ('LICENSE', 'THIRD_PARTY_NOTICES.md', 'SECURITY.md'):
        shutil.copyfile(ROOT / path, runtime.parent / path)
    # Only the pinned native program and notices. Never copy a user's Codex home.
    native = runtime / 'zero_doc/bin'
    native.mkdir()
    shutil.copyfile(fetch(*CODEX, filename=f'codex-{CODEX_VERSION}-x64.exe'), native / 'codex.exe')
    for name, digest in CODEX_NOTICES.items():
        url = f'https://raw.githubusercontent.com/openai/codex/{CODEX_TAG}/{name}'
        shutil.copyfile(fetch(url, digest, f'codex-{CODEX_VERSION}-{name}'), native / name)


def build(stage):
    app = stage / 'app'
    runtime = app / 'runtime'
    print('Preparing isolated Windows runtime', flush=True)
    stage_runtime(runtime)
    shutil.copyfile(HERE / "zero-doc.ico", stage / "zero-doc.ico")
    python = [runtime / 'python.exe', '-I', '-B', '-X', 'utf8']
    subprocess.run([*python, HERE / 'check_runtime.py', stage, CODEX_VERSION], check=True)
    compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([compiler, '/nologo', '/target:winexe', '/platform:x64', '/codepage:65001',
                    '/optimize+', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll',
                    f'/win32icon:{stage / "zero-doc.ico"}', f'/out:{app / "zero-doc.exe"}',
                    HERE / 'Launcher.cs'], check=True)
    with ZipFile(fetch(*INNO)) as archive:
        archive.extractall(stage / 'inno')
    print('Building installer', flush=True)
    subprocess.run([stage / 'inno/tools/ISCC.exe', '/Qp', f'/DStage={stage}',
                    f'/DDestination={stage}', f'/DAppVersion={VERSION}', HERE / 'setup.iss'],
                   check=True)
    portable = stage / (NAME + '-portable.zip')
    with ZipFile(portable, 'x', compression=ZIP_DEFLATED, compresslevel=5) as z:
        for file in sorted(app.rglob('*')):
            if file.is_file():
                z.write(file, Path('zero-doc') / file.relative_to(app))
    DIST.mkdir(exist_ok=True)
    for path in (stage / (NAME + '-setup.exe'), portable):
        target = DIST / path.name
        shutil.copyfile(path, target)
        digest = sha256(target)
        (DIST / (path.name + '.sha256')).write_text(f'{digest}  {path.name}\n', encoding='ascii')
        print(target, digest, flush=True)


if __name__ == '__main__':
    if sys.platform != 'win32':
        sys.exit('Run on Windows x64 with Python 3.11 or newer.')
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='zero-doc-build-') as work:
        build(Path(work))
