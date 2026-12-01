"""CLI boundary: JSON diagnostics, bounded inspection and service dispatch."""
import argparse
import json
import math
import os
import platform
import sys
import tempfile
from pathlib import Path
from pydantic import ValidationError
from .services import Package, ZeroDocError, apply, validate
from .templates import fill_template, validate_template
from .environment import discover_backends, office_status


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ZeroDocError('invalid_arguments', message, 2)


def build_parser():
    parser = Parser(prog='zero-doc')
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('doctor', 'inspect', 'apply', 'validate', 'render', 'fill-template', 'validate-template', 'pipeline', 'collect-call', 'prepare-proposal'):
        command = sub.add_parser(name)
        command.add_argument('--json', action='store_true')
        command.add_argument('--output')
        if name != 'doctor': command.add_argument('source')
        if name == 'collect-call': command.add_argument('--output-dir', required=True)
        if name == 'prepare-proposal':
            command.add_argument('--material', action='append', default=[])
            command.add_argument('--bundle', help='Downloaded IRIS snapshot directory')
        if name in ('validate', 'validate-template'): command.add_argument('result')
        if name in ('apply', 'validate', 'fill-template', 'validate-template', 'pipeline'):
            command.add_argument('--plan', required=True)
        if name in ('apply', 'fill-template'): command.add_argument('--dry-run', action='store_true')
        if name in ('fill-template', 'validate-template'): command.add_argument('--template', required=True)
        if name == 'inspect':
            command.add_argument('--summary', action='store_true')
            command.add_argument('--compact', action='store_true')
            command.add_argument('--node-id', action='append', default=[])
            command.add_argument('--offset', type=int, default=0)
            command.add_argument('--limit', type=int, default=100)
        if name == 'render':
            command.add_argument('--output-dir', required=True)
            command.add_argument('--backend', choices=['hancom', 'word'], default='hancom')
            command.add_argument('--timeout', type=float, default=60)
        if name == 'pipeline':
            command.add_argument('--contract')
            command.add_argument('--template')
            command.add_argument('--output-dir', required=True)
            command.add_argument('--backend', choices=['hancom','word'])
            command.add_argument('--timeout', type=float, default=60)
    bind = sub.add_parser('bind-rules')
    bind.add_argument('template')
    bind.add_argument('--contract',required=True)
    bind.add_argument('--bindings',required=True,help='JSON mapping rule groups to evidence IDs')
    bind.add_argument('--material',action='append',default=[])
    bind.add_argument('--reviewer',required=True)
    bind.add_argument('--output',required=True)
    search = sub.add_parser('search-calls')
    search.add_argument('query')
    search.add_argument('--page',type=int,default=1)
    search.add_argument('--status',choices=['ancmPre','ancmIng','ancmEnd'],default='ancmIng')
    search.add_argument('--output')
    packet = sub.add_parser('check-submission')
    packet.add_argument('run_dir')
    packet.add_argument('--packet',required=True)
    packet.add_argument('--output')
    author = sub.add_parser('write-proposal', help='Map memo facts with Codex and compile the reviewed form')
    author.add_argument('template')
    author.add_argument('--facts', required=True)
    author.add_argument('--contract',required=True)
    author.add_argument('--backend',choices=['word','hancom'])
    author.add_argument('--output-dir',required=True)
    author.add_argument('--output')
    compare = sub.add_parser('compare-calls')
    compare.add_argument('old')
    compare.add_argument('new')
    compare.add_argument('--output')
    convert = sub.add_parser('convert-form')
    convert.add_argument('source')
    convert.add_argument('--destination', required=True)
    convert.add_argument('--output', help='Optional conversion report JSON')
    return parser


def inspect_selection(args):
    if args.offset < 0 or not 1 <= args.limit <= 1000:
        raise ZeroDocError('invalid_arguments', 'offset must be >= 0; limit must be 1..1000.', 2)
    report = Package(args.source).inspect()
    nodes = report['nodes']
    report['total_nodes'] = len(nodes)
    if args.summary:
        return {'source_sha256':report['source_sha256'],'format':report['format'],
                'total_nodes':len(nodes),'editable_nodes':sum(bool(n['editable']) for n in nodes),
                'edit_blocked':report['edit_blocked'],'warnings':report['warnings']}
    if args.node_id:
        by_id = {node['id']: node for node in nodes}
        if any(key not in by_id for key in args.node_id):
            raise ZeroDocError('target_missing', 'Requested node ID does not exist.', 2)
        nodes = [by_id[key] for key in dict.fromkeys(args.node_id)]
    report['matched_nodes'] = len(nodes)
    report['nodes'] = nodes[args.offset:args.offset + args.limit]
    report['offset'] = args.offset
    report['has_more'] = args.offset + args.limit < len(nodes)
    if args.compact:
        report['nodes'] = [{k:n[k] for k in ('id','text','editable')} for n in report['nodes']]
    return report


def run(args):
    if args.command == 'bind-rules':
        from .proposal import bind_rules
        return bind_rules(args.template,json.loads(Path(args.contract).read_text(encoding='utf-8-sig')),args.material,
                          json.loads(Path(args.bindings).read_text(encoding='utf-8-sig')),args.reviewer)
    if args.command == 'search-calls':
        from .call_intake import search_calls
        return search_calls(args.query,args.page,args.status)
    if args.command == 'check-submission':
        from .submission import check_submission
        return check_submission(args.run_dir,args.packet)
    if args.command == 'write-proposal':
        from .proposal_author import write_proposal
        return write_proposal(args.template,json.loads(Path(args.contract).read_text(encoding='utf-8-sig')),
                              Path(args.facts).read_text(encoding='utf-8-sig'),args.output_dir,args.backend)
    if args.command == 'compare-calls':
        from .proposal_bundle import compare_snapshots
        return compare_snapshots(args.old, args.new)
    if args.command == 'convert-form':
        from .hwp_bridge import convert_document
        if Path(args.destination).suffix.lower() != '.hwpx':
            raise ZeroDocError('invalid_output', '변환된 양식은 .hwpx로 저장하세요.', 2)
        return convert_document(args.source, args.destination, discard_scripts=True)
    if args.command == 'doctor':
        backends = discover_backends()
        for name in ('word', 'hancom'):
            backends[name]['pdf'] = office_status(name, backends[name]['executable'], pdf=True)
        hwp = office_status('hancom', backends['hancom']['executable'], pdf=False)
        return {'python': platform.python_version(), 'os': platform.platform(),
                'backends': backends, 'render': 'experimental', 'hwp': hwp['status'],
                'hwp_conversion': hwp}
    if args.command == 'inspect': return inspect_selection(args)
    if args.command == 'collect-call':
        from .call_intake import collect_call
        return collect_call(args.source, args.output_dir)
    if args.command == 'prepare-proposal':
        from .proposal import prepare_proposal
        return prepare_proposal(args.source, args.material, args.bundle)
    if args.command == 'render':
        if not math.isfinite(args.timeout) or not 0 < args.timeout <= 3600:
            raise ZeroDocError('invalid_arguments', 'timeout must be finite and between 0 and 3600 seconds.', 2)
        from .renderers.service import render_document
        return render_document(args.source, args.output_dir, backend=args.backend, timeout=args.timeout)
    plan = json.loads(Path(args.plan).read_text(encoding='utf-8-sig'))
    if args.command == 'pipeline':
        from .pipeline import run_pipeline
        contract = json.loads(Path(args.contract).read_text(encoding='utf-8-sig')) if args.contract else None
        return run_pipeline(args.source,plan,args.output_dir,args.template,args.backend,args.timeout,contract)
    if args.command == 'fill-template':
        return fill_template(args.source, args.template, plan, args.output, args.dry_run)
    if args.command == 'validate-template':
        return validate_template(args.source, args.template, plan, args.result)
    if args.command == 'apply': return apply(args.source, plan, args.output, args.dry_run)
    return validate(args.source, args.result, plan)


def write_report(path, result):
    # Serialize first: a failed encoder must never leave a successful-looking file.
    payload = json.dumps(result, ensure_ascii=False, indent=2).encode('utf-8')
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix='.zero-doc-report-', suffix='.json', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as target:
            target.write(payload)
        os.link(temporary, path)  # Exclusive publication, including racing writers.
    finally:
        os.unlink(temporary)


def main(argv=None):
    code = 0
    try:
        args = build_parser().parse_args(argv)
        report_output = args.output if args.command not in ('apply', 'fill-template') else None
        if report_output and os.path.lexists(report_output):
            raise ZeroDocError('output_exists', 'Existing report is not overwritten.', 2)
        result = run(args)
        if result.get('status') == 'failed': code = 4
        if report_output: write_report(report_output, result)
    except Exception as exc:
        code = exc.exit_code if isinstance(exc, ZeroDocError) else 2 if isinstance(exc, (ValidationError, ValueError, OSError)) else 5
        result = {'code': getattr(exc, 'code', 'invalid_input' if code == 2 else 'execution_failed'),
                  'message': exc.message if isinstance(exc, ZeroDocError) else '입력 또는 실행 오류. 파일과 schema를 확인하세요.',
                  'target_id': None, 'retryable': False, 'suggested_action': '입력·지원 범위 확인'}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == '__main__': sys.exit(main())
