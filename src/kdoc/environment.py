"""Passive backend discovery: installation is not proof of usable automation."""
import os
from pathlib import Path
import shutil

def discover_backends():
    roots=[Path(os.environ.get('ProgramFiles','C:/Program Files')),Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))]
    patterns={'word':['Microsoft Office/root/Office*/WINWORD.EXE'],'hancom':['Hnc/Office */HOffice*/Bin/Hwp.exe'],'libreoffice':['LibreOffice/program/soffice.exe']}
    found={}
    for name,ps in patterns.items():
        candidates=[str(p) for root in roots for pat in ps for p in root.glob(pat)]
        path=shutil.which({'word':'winword','hancom':'Hwp','libreoffice':'soffice'}[name])
        found[name]={'executable':path or (candidates[0] if candidates else None),'automation':'not_checked','renderer_in_cli':'not_implemented'}
    return found
