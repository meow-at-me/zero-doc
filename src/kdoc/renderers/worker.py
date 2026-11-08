"""Isolated Windows COM worker. Nothing is printed on the CLI JSON stream."""
import json
from pathlib import Path
import sys


def run(job):
    def stage(value):
        (Path(job['work'])/'progress.json').write_text(json.dumps({'stage':value}),encoding='utf-8')
    stage('dependencies')
    try:
        import psutil
        import win32com.client
        import win32process
    except ImportError:
        return {'status':'error','code':'render_dependency_missing','message':'Install kdoc-refiner[render] on Windows.','exit_code':3}
    app = None
    owned = False
    doc = None
    name = 'hwp.exe' if job['backend'] == 'hancom' else 'winword.exe'
    existing = {p.pid for p in psutil.process_iter(['name']) if (p.info['name'] or '').lower() == name}
    try:
        stage('create_application')
        app = win32com.client.DispatchEx('HWPFrame.HwpObject' if job['backend']=='hancom' else 'Word.Application')
        if job['backend']=='hancom':
            hwnd = app.XHwpWindows.Item(0).WindowHandle
            _, pid = win32process.GetWindowThreadProcessId(int(hwnd))
        else:
            # Word Application has no reliable Hwnd across automation versions.
            # Refuse ambiguous/reused processes rather than touching an existing session.
            fresh = [p.pid for p in psutil.process_iter(['name'])
                     if (p.info['name'] or '').lower() == name and p.pid not in existing]
            if len(fresh) != 1:
                return {'status':'error','code':'backend_instance_reused','message':'Cannot uniquely identify a new Word process.','exit_code':3}
            pid = fresh[0]
        process = psutil.Process(pid)
        if pid in existing or process.name().lower() != name:
            return {'status':'error','code':'backend_instance_reused','message':'Desktop automation did not create a dedicated process.','exit_code':3}
        owned = True
        Path(job['lease']).write_text(json.dumps({'pid':pid,'created':process.create_time(),'name':name}),encoding='utf-8')
        if job['backend'] == 'hancom':
            app.XHwpWindows.Item(0).Visible = False
            version = str(app.Version)
            stage('open_document')
            if not app.Open(job['source'],'HWPX',''): raise RuntimeError('Open failed')
            stage('export_pdf')
            if not app.SaveAs(job['pdf'],'PDF',''): raise RuntimeError('Save failed')
        else:
            app.Visible = False
            app.DisplayAlerts = 0
            app.AutomationSecurity = 3
            old_links = app.Options.UpdateLinksAtOpen
            app.Options.UpdateLinksAtOpen = False
            version = str(app.Version)
            try:
                stage('open_document')
                doc = app.Documents.Open(job['source'],ConfirmConversions=False,ReadOnly=True,
                                         AddToRecentFiles=False,Visible=False,OpenAndRepair=False,NoEncodingDialog=True)
                doc.Repaginate()
                stage('export_pdf')
                doc.ExportAsFixedFormat(job['pdf'],17)
            finally:
                app.Options.UpdateLinksAtOpen = old_links
        return {'status':'ok','backend':job['backend'],'version':version,'application_reopen':'pass'}
    except Exception as exc:
        progress = json.loads((Path(job['work'])/'progress.json').read_text(encoding='utf-8'))['stage']
        # Report only exception type and HRESULT, never document text or local paths.
        detail = type(exc).__name__ + ':' + str(getattr(exc, 'hresult', 'none'))
        return {'status':'error','code':'render_failed','message':f'Desktop backend failed at {progress} ({detail}).','exit_code':5}
    finally:
        if owned:
            stage('close_application')
            if doc is not None:
                try: doc.Close(False)
                except Exception: pass
            try: app.Quit()
            except Exception: pass


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    report = run(job)
    Path(job['worker_report']).write_text(json.dumps(report),encoding='utf-8')
    sys.exit(0 if report['status']=='ok' else report.get('exit_code',5))
