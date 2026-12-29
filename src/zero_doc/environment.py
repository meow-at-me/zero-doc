"""Passive backend discovery: installation is not proof of usable automation."""
from importlib.util import find_spec
import os
from pathlib import Path
import shutil
import sys

def discover_backends():
    roots=[Path(os.environ.get('ProgramFiles','C:/Program Files')),Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))]
    patterns={'word':['Microsoft Office/root/Office*/WINWORD.EXE', 'Microsoft Office/Office*/WINWORD.EXE'],'hancom':['Hnc/Office */HOffice*/Bin/Hwp.exe'],'libreoffice':['LibreOffice/program/soffice.exe']}
    found={}
    for name,ps in patterns.items():
        candidates, warnings = set(), []
        for root in roots:
            for pat in ps:
                try:
                    candidates.update(str(p) for p in root.glob(pat) if p.is_file())
                except OSError:
                    warnings.append(f'Cannot inspect installation directory: {root}')
        candidates = sorted(candidates)
        path=shutil.which({'word':'winword','hancom':'Hwp','libreoffice':'soffice'}[name])
        if path and not Path(path).is_file(): path = None
        found[name]={'executable':path or (candidates[0] if candidates else None),'automation':'not_checked','renderer_in_cli':'experimental' if name in ('word','hancom') else 'not_implemented','discovery_warnings':sorted(set(warnings))}
    return found


def office_requirements(backend, *, pdf):
    """Report missing Python dependencies without starting an Office process."""
    modules = {'pywin32': ('win32com', 'win32process', 'pythoncom'), 'psutil': ('psutil',)}
    if backend == 'hancom' and not pdf:
        modules['olefile'] = ('olefile',)
    if pdf:
        modules['pypdfium2'] = ('pypdfium2',)
        modules['Pillow'] = ('PIL',)
    return [package for package, names in modules.items()
            if any(find_spec(name) is None for name in names)]


def office_status(backend, executable, *, pdf):
    missing = office_requirements(backend, pdf=pdf)
    if sys.platform != 'win32':
        status = 'requires_windows'
    elif missing:
        status = 'missing_dependencies'
    elif not executable:
        status = 'application_not_detected'
    else:
        status = 'detected'
    return {'status': status, 'missing_packages': missing, 'automation': 'not_checked'}
