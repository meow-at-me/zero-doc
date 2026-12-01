"""Isolated Hancom conversion. Never register security bypass modules."""
import json
from pathlib import Path
import sys


def run(job):
    work=Path(job['work'])
    def stage(name):
        (work/'progress.json').write_text(json.dumps({'stage':name}),encoding='utf-8')
    app=None;owned=False
    try:
        import psutil
        import win32com.client
        import win32process
        existing={p.pid for p in psutil.process_iter(['name']) if (p.info['name'] or '').lower()=='hwp.exe'}
        stage('create_application')
        app=win32com.client.DispatchEx('HWPFrame.HwpObject')
        _,pid=win32process.GetWindowThreadProcessId(int(app.XHwpWindows.Item(0).WindowHandle))
        process=psutil.Process(pid)
        if pid in existing or process.name().lower()!='hwp.exe':
            return {'status':'error','code':'backend_instance_reused','message':'A dedicated Hancom process could not be identified.'}
        owned=True
        Path(job['lease']).write_text(json.dumps({'pid':pid,'created':process.create_time(),'name':'hwp.exe'}),encoding='utf-8')
        app.XHwpWindows.Item(0).Visible=False
        version=str(app.Version)
        def save_as(path, format_name):
            # Hancom documents this mask for conversion Continue/Cancel prompts.
            # Scope it to saves in our private work directory, never document opens.
            old=app.SetMessageBoxMode(0x10)
            try:return app.SaveAs(str(path),format_name,'')
            finally:app.SetMessageBoxMode(old)
        stage('open_source')
        if not app.Open(job['source'],job['input_format'],''):raise RuntimeError('source_open')
        stage('baseline_export')
        if not save_as(work/'baseline.hwpx','HWPX'):raise RuntimeError('baseline_export')
        stage('save_output')
        if not save_as(job['output'],job['output_format']):raise RuntimeError('output_save')
        stage('clear_source')
        app.Clear(1)
        stage('reopen_output')
        if not app.Open(job['output'],job['output_format'],''):raise RuntimeError('output_reopen')
        stage('roundtrip_export')
        if not save_as(work/'roundtrip.hwpx','HWPX'):raise RuntimeError('roundtrip_export')
        return {'status':'ok','backend_version':version,'application_reopen':'pass'}
    except ImportError:
        return {'status':'error','code':'bridge_dependency_missing','message':'Install Windows Hancom bridge dependencies.'}
    except Exception as exc:
        progress=json.loads((work/'progress.json').read_text(encoding='utf-8')) if (work/'progress.json').exists() else {'stage':'dependencies'}
        return {'status':'error','code':'conversion_failed','message':f"Hancom conversion failed at {progress['stage']} ({type(exc).__name__}:{getattr(exc,'hresult','none')})."}
    finally:
        if owned:
            try:app.Quit()
            except Exception:pass


if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    report=run(job)
    Path(job['worker_report']).write_text(json.dumps(report),encoding='utf-8')
    sys.exit(0 if report['status']=='ok' else 5)
