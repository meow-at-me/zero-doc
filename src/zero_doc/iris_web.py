"""Local web entry points for public calls, reviewed rules and memo authoring."""
import json
from pathlib import Path
import secrets
import threading
from .call_intake import collect_call, search_calls
from .hwp_bridge import convert_document
from .package import ZeroDocError
from .proposal import prepare_proposal
from .proposal_bundle import read_bundle
from .proposal_author import write_proposal


def dispatch(handler, action, data):
    server=handler.server
    root=Path(server.work.name)
    if action=='search':
        return handler.respond(search_calls(data['query']))
    if action=='collect':
        case=secrets.token_hex(12)
        directory=root/('iris_'+case)
        collect_call(data['url'],directory)
        return handler.respond({'case':case,'files':read_bundle(directory)['documents']})
    case=data['case']
    if not isinstance(case,str) or len(case)!=24 or any(c not in '0123456789abcdef' for c in case):
        raise ZeroDocError('invalid_case','수집한 공고를 선택하세요.',2)
    directory=root/('iris_'+case)
    if not directory.is_dir():
        raise ZeroDocError('invalid_case','수집한 공고를 찾을 수 없습니다.',2)
    if action=='prepare':
        inventory=read_bundle(directory)['documents']
        selected=next((d for d in inventory if d['file']==data['file']),None)
        if selected is None:
            raise ZeroDocError('invalid_template','수집 목록에서 양식을 선택하세요.',2)
        template=directory/selected['file']
        if template.suffix.lower()=='.hwp':
            template_dir=directory/'converted'
            template_dir.mkdir(exist_ok=True)
            converted=template_dir/(selected['sha256']+'.hwpx')
            with server.lock:
                if not converted.exists():
                    conversion=convert_document(template,converted,discard_scripts=True)
                    converted.with_suffix('.json').write_text(json.dumps(conversion,ensure_ascii=False),encoding='utf-8')
            template=converted
        prepared=prepare_proposal(template,bundle=directory)
        key=secrets.token_hex(12)
        (directory/(key+'.json')).write_text(json.dumps({'template':str(template),'preparation':prepared,
            'source_file':selected},ensure_ascii=False),encoding='utf-8')
        return handler.respond({'selection':key,'preparation':prepared})
    if action!='write':
        raise ZeroDocError('invalid_request','지원하지 않는 동작입니다.',2)
    selected=data['selection']
    if not isinstance(selected,str) or len(selected)!=24 or any(c not in '0123456789abcdef' for c in selected):
        raise ZeroDocError('invalid_template','분석한 양식을 선택하세요.',2)
    session=json.loads((directory/(selected+'.json')).read_text(encoding='utf-8'))
    template=Path(session['template'])
    packet={'manifest':json.loads((directory/'manifest.json').read_text(encoding='utf-8')),
            'source_file':session['source_file'],'preparation':session['preparation']}
    if template.parent.name=='converted':
        packet['conversion']=json.loads(template.with_suffix('.json').read_text(encoding='utf-8'))
    with server.lock:
        if server.state['state']=='running':
            raise ZeroDocError('busy','진행 중인 작성을 먼저 완료하세요.',2)
        out=server.history_root/('iris_'+secrets.token_hex(8))
        server.state={'state':'running','artifacts':[]}
        def generate():
            from .webapp import error_info
            try:
                result=write_proposal(template,data['contract'],data['facts'],out,
                                      'hancom' if template.suffix.lower()=='.hwpx' else 'word',intake_record=packet)
                with server.lock:
                    if result['status']=='needs_input':
                        server.state={'state':'needs_input','report':result,'artifacts':[]}
                    else:
                        server.restore(out.name)
            except Exception as exc:
                with server.lock:
                    server.state={'state':'failed','error':error_info(exc),'artifacts':[]}
        server.job=threading.Thread(target=generate,daemon=False)
        server.job.start()
        return handler.respond(server.state,202)
