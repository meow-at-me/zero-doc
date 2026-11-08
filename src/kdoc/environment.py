"""Passive backend discovery: installation is not proof of usable automation."""
import os
from pathlib import Path
import shutil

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
