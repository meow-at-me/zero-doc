import argparse
import json
import platform
import shutil
import sys
from pathlib import Path
from pydantic import ValidationError
from .services import Package, KdocError, apply, validate
from .templates import fill_template, validate_template
from .environment import discover_backends

def main():
    p = argparse.ArgumentParser(prog='kdoc')
    sub = p.add_subparsers(dest='command',required=True)
    for name in ('doctor','inspect','apply','validate','render','fill-template','validate-template'):
        s = sub.add_parser(name)
        s.add_argument('--json',action='store_true')
        s.add_argument('--output')
        if name != 'doctor': s.add_argument('source')
        if name in ('validate','validate-template'): s.add_argument('result')
        if name in ('apply','validate','fill-template','validate-template'): s.add_argument('--plan',required=True)
        if name in ('apply','fill-template'): s.add_argument('--dry-run',action='store_true')
        if name in ('fill-template','validate-template'): s.add_argument('--template',required=True)
    args = p.parse_args()
    code = 0
    try:
        if args.command == 'doctor':
            result = {'python':platform.python_version(),'os':platform.platform(),'backends':discover_backends(),'render':'not_implemented','hwp':'not_supported'}
        elif args.command == 'inspect': result = Package(args.source).inspect()
        elif args.command == 'render': raise KdocError('backend_unavailable','렌더링 backend 미구현',3)
        else:
            plan = json.loads(Path(args.plan).read_text(encoding='utf-8-sig'))
            if args.command == 'fill-template': result = fill_template(args.source,args.template,plan,args.output,args.dry_run)
            elif args.command == 'validate-template': result = validate_template(args.source,args.template,plan,args.result)
            else: result = apply(args.source,plan,args.output,args.dry_run) if args.command == 'apply' else validate(args.source,args.result,plan)
            if result['status'] == 'failed': code = 4
        if args.output and args.command not in ('apply','fill-template'):
            with open(args.output,'x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2)
    except Exception as e:
        code = e.exit_code if isinstance(e,KdocError) else 2 if isinstance(e,(ValidationError,ValueError,OSError)) else 5
        result = {'code':getattr(e,'code','invalid_input' if code==2 else 'execution_failed'),'message':e.message if isinstance(e,KdocError) else '입력 또는 실행 오류. 파일과 schema를 확인하세요.','target_id':None,'retryable':False,'suggested_action':'입력·지원 범위 확인'}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return code

if __name__ == '__main__': sys.exit(main())
