"""Compare a generated proposal against the applicant's local submission packet."""
from datetime import date
import json
from pathlib import Path
from pydantic import Field
from .package import ZeroDocError, Package, sha
from .proposal import Strict


class Packet(Strict):
    web_values: dict[str,str] = Field(default_factory=dict)
    attachments: dict[str,str] = Field(default_factory=dict)
    required_attachments: list[str] = Field(default_factory=list)
    # Node IDs of ISO dates, in their required chronological order.
    timeline: list[str] = Field(default_factory=list)


def check_submission(run_dir, packet_file):
    root = Path(run_dir)
    packet_file = Path(packet_file).resolve()
    packet = Packet.model_validate_json(packet_file.read_bytes())
    report = json.loads((root/'report.json').read_text(encoding='utf-8'))
    result = (root/report['result']).resolve()
    if result.parent != root.resolve() or sha(result)!=report['output_sha256']:
        raise ZeroDocError('stale_result','출력물과 생성 기록이 다릅니다.', 2)
    changes = json.loads((root/'changes.json').read_text(encoding='utf-8'))
    nodes = {n['id']:n['text'] for n in Package(result).inspect()['nodes']}
    values = {}
    for m in changes['mappings']:
        values.setdefault(m['template_node_id'],[]).append(nodes[m['result_node_id']])
    values = {k:'\n'.join(v) for k,v in values.items()}
    checks = []
    for node, value in packet.web_values.items():
        checks.append({'kind':'web_value','node':node,'status':'pass' if values.get(node)==value else 'fail'})
    for name in dict.fromkeys([*packet.required_attachments,*packet.attachments]):
        relative = packet.attachments.get(name)
        path = (packet_file.parent/relative).resolve() if relative else None
        if path and not path.is_relative_to(packet_file.parent):
            raise ZeroDocError('invalid_attachment','첨부파일은 제출 자료 폴더 안에 있어야 합니다.',2)
        valid = path is not None and path.is_file() and path.stat().st_size>0
        checks.append({'kind':'attachment','name':name,'status':'pass' if valid else 'fail',
                       'sha256':sha(path) if valid else None})
    if packet.timeline:
        try:
            dates = [date.fromisoformat(values[k]) for k in packet.timeline]
            valid = len(dates)>=2 and dates==sorted(dates)
        except (KeyError, ValueError):
            valid = False
        checks.append({'kind':'timeline','nodes':packet.timeline,'status':'pass' if valid else 'fail'})
    compliance = json.loads((root/'compliance.json').read_text(encoding='utf-8'))
    failed = report['status']=='failed' or compliance['status']=='failed' or any(c['status']=='fail' for c in checks)
    return {'status':'failed' if failed else 'needs_review', 'output_sha256':sha(result),'checks':checks,
            'form_checks':compliance,'submission_ready':False}
