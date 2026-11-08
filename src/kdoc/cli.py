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
from .services import Package, KdocError, apply, validate
from .templates import fill_template, validate_template
from .environment import discover_backends


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise KdocError('invalid_arguments', message, 2)


def build_parser():
    parser = Parser(prog='kdoc')
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('doctor', 'inspect', 'apply', 'validate', 'render', 'fill-template', 'validate-template', 'pipeline'):
        command = sub.add_parser(name)
        command.add_argument('--json', action='store_true')
        command.add_argument('--output')
        if name != 'doctor': command.add_argument('source')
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
            command.add_argument('--template')
            command.add_argument('--output-dir', required=True)
            command.add_argument('--backend', choices=['hancom','word'])
            command.add_argument('--timeout', type=float, default=60)
    return parser


def inspect_selection(args):
    if args.offset < 0 or not 1 <= args.limit <= 1000:
        raise KdocError('invalid_arguments', 'offset must be >= 0; limit must be 1..1000.', 2)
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
            raise KdocError('target_missing', 'Requested node ID does not exist.', 2)
        nodes = [by_id[key] for key in dict.fromkeys(args.node_id)]
    report['matched_nodes'] = len(nodes)
    report['nodes'] = nodes[args.offset:args.offset + args.limit]
    report['offset'] = args.offset
    report['has_more'] = args.offset + args.limit < len(nodes)
    if args.compact:
        report['nodes'] = [{k:n[k] for k in ('id','text','editable')} for n in report['nodes']]
    return report


def run(args):
    if args.command == 'doctor':
        return {'python': platform.python_version(), 'os': platform.platform(),
                'backends': discover_backends(), 'render': 'experimental', 'hwp': 'not_supported'}
    if args.command == 'inspect': return inspect_selection(args)
    if args.command == 'render':
        if not math.isfinite(args.timeout) or not 0 < args.timeout <= 3600:
            raise KdocError('invalid_arguments', 'timeout must be finite and between 0 and 3600 seconds.', 2)
        from .renderers.service import render_document
        return render_document(args.source, args.output_dir, backend=args.backend, timeout=args.timeout)
    plan = json.loads(Path(args.plan).read_text(encoding='utf-8-sig'))
    if args.command == 'pipeline':
        from .pipeline import run_pipeline
        return run_pipeline(args.source,plan,args.output_dir,args.template,args.backend,args.timeout)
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
    fd, temporary = tempfile.mkstemp(prefix='.kdoc-report-', suffix='.json', dir=path.parent)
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
            raise KdocError('output_exists', 'Existing report is not overwritten.', 2)
        result = run(args)
        if result.get('status') == 'failed': code = 4
        if report_output: write_report(report_output, result)
    except Exception as exc:
        code = exc.exit_code if isinstance(exc, KdocError) else 2 if isinstance(exc, (ValidationError, ValueError, OSError)) else 5
        result = {'code': getattr(exc, 'code', 'invalid_input' if code == 2 else 'execution_failed'),
                  'message': exc.message if isinstance(exc, KdocError) else '입력 또는 실행 오류. 파일과 schema를 확인하세요.',
                  'target_id': None, 'retryable': False, 'suggested_action': '입력·지원 범위 확인'}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == '__main__': sys.exit(main())
