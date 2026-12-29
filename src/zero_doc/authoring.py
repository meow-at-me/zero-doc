"""One bounded Codex authoring call; no repository context or document tools."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter
from pydantic import ValidationError
from .drafting import DocumentDraft, check_draft, AUTHORING_INSTRUCTIONS
from .package import ZeroDocError

BUNDLED_CODEX = Path(__file__).resolve().parent / 'bin' / 'codex.exe'


def codex_command():
    if sys.platform == 'win32' and BUNDLED_CODEX.is_file():
        return [str(BUNDLED_CODEX)]
    executable = shutil.which('codex.exe') or shutil.which('codex')
    if executable and Path(executable).suffix.lower() not in ('.cmd','.bat','.ps1'):
        return [executable]
    # npm installs a shell shim; invoke its JS entrypoint directly, without a shell.
    shim = executable or shutil.which('codex.cmd') or shutil.which('codex.ps1')
    entry = Path(shim).parent/'node_modules/@openai/codex/bin/codex.js' if shim else None
    if entry and os.name == 'nt':
        native=entry.parent.parent/'node_modules/@openai/codex-win32-x64/vendor/x86_64-pc-windows-msvc/bin/codex.exe'
        if native.is_file(): return [str(native)]
    node = shutil.which('node')
    if node and entry and entry.is_file():
        return [node, str(entry)]
    raise ZeroDocError('authoring_unavailable', 'AI 연결 프로그램이 없습니다. 최신 zero-doc 설치판이나 무설치판을 사용하세요.', 3)

def author_document(text, timeout=150, profile='auto', form='auto'):
    if not isinstance(text,str) or not text.strip() or len(text)>12000:
        raise ZeroDocError('invalid_text','자동 작성은 1~12,000자까지 지원합니다.',2)
    from .drafting import build_authoring_prompt
    schema = DocumentDraft.model_json_schema()
    raw, report = structured_authoring(build_authoring_prompt(text,profile,form),schema,timeout)
    try:
        return check_draft(raw,text),report
    except ValidationError as exc:
        error = exc.errors(include_input=False, include_context=False, include_url=False)[0]
        # An unexpected JSON property name can itself contain the user's text.
        fields = set(schema['properties'])
        for definition in schema.get('$defs', {}).values():
            fields.update(definition.get('properties', {}))
        location = 'draft'
        for part in error['loc']:
            if isinstance(part, int):
                location += f'[{part}]'
            elif part in fields:
                location += f'.{part}'
            else:
                location += '[추가 필드]'
        raise ZeroDocError('invalid_draft',
            f"작성 결과 형식 오류. 검사 위치 {location}, 오류 유형 {error['type']}.",4) from None
    except (ValueError,TypeError):
        raise ZeroDocError('invalid_draft','작성 결과 형식이 올바르지 않습니다. 다시 실행하세요.',4)


def structured_authoring(prompt, schema, timeout=150):
    start=perf_counter()
    with tempfile.TemporaryDirectory(prefix='zero_doc_author_') as folder:
        folder=Path(folder)
        # Structured output requires all keys, including an empty needs_input list.
        def require_keys(node):
            if isinstance(node,dict):
                if 'properties' in node:node['required']=list(node['properties'])
                for value in node.values():require_keys(value)
            elif isinstance(node,list):
                for value in node:require_keys(value)
        require_keys(schema)
        schema_path=folder/'schema.json';output=folder/'draft.json'
        schema_path.write_text(json.dumps(schema),encoding='utf-8')
        command=codex_command()+['exec','--ignore-user-config','--skip-git-repo-check',
            '--ephemeral','--sandbox','read-only','-c','features.shell_tool=false',
            '--output-schema',str(schema_path),'--output-last-message',str(output),
            '--color','never','-']
        env=os.environ.copy()
        # Nested invocation is a separate bounded draft task, not the parent agent session.
        env.pop('CODEX_THREAD_ID',None)
        try:
            result=subprocess.run(command,input=prompt,encoding='utf-8',errors='replace',
                stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,cwd=folder,env=env,
                timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except subprocess.TimeoutExpired:
            raise ZeroDocError('authoring_timeout','문서 작성 시간이 초과됐습니다. 다시 실행하세요.',5)
        if result.returncode or not output.exists():
            raise ZeroDocError('authoring_failed','Codex 문서 작성에 실패했습니다. 로그인·연결 상태를 확인하세요.',5)
        try:
            draft=json.loads(output.read_text(encoding='utf-8'))
        except (ValueError,TypeError):
            raise ZeroDocError('invalid_draft','작성 결과 형식이 올바르지 않습니다. 다시 실행하세요.',4)
    return draft, {'provider':'codex','external_processing':True,'calls':1,
                   'seconds':round(perf_counter()-start,3),'meaning':'not_checked'}
