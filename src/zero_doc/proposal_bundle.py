"""Resolve a collected IRIS snapshot and compare its public attachments."""
import json
from pathlib import Path
from .call_intake import iris_url
from .package import ZeroDocError, sha


def read_bundle(folder):
    folder = Path(folder).resolve()
    manifest = json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    iris_url(manifest['source_url'])
    if sha(folder/'announcement.html') != manifest['announcement_sha256']:
        raise ZeroDocError('stale_announcement', '수집한 공고 HTML이 변경되었습니다.', 2)
    documents = []
    for attachment in manifest['attachments']:
        for entry in [attachment, *attachment['members']]:
            path = (folder/entry['file']).resolve()
            if not path.is_relative_to(folder) or not path.is_file() or sha(path)!=entry['sha256']:
                raise ZeroDocError('stale_attachment', '첨부파일이 없거나 수집 당시와 다릅니다.', 2)
            name = path.stem.replace(' ', '')
            role = 'reference'
            for marker, kind in [('웹입력','web_input'), ('작성서식','upload_template'),
                                 ('동의서','consent'), ('공고문','announcement'), ('RFP','rfp'),
                                 ('연구개발비','budget_guidance'),('관리지침','management_guidance')]:
                if marker in name:
                    role = kind
                    break
            documents.append({'file':entry['file'], 'sha256':entry['sha256'], 'role_candidate':role})
    return {'source_url':manifest['source_url'], 'retrieved_at':manifest['retrieved_at'],
            'announcement_sha256':manifest['announcement_sha256'],'documents':documents}


def compare_snapshots(old, new):
    from urllib.parse import parse_qs, urlsplit
    previous, current = read_bundle(old), read_bundle(new)
    ids = [parse_qs(urlsplit(s['source_url']).query).get('ancmId') for s in (previous,current)]
    if not ids[0] or ids[0]!=ids[1]:
        raise ZeroDocError('different_call','동일 공고의 수집본을 지정하세요.',2)
    before, after = [{x['file']:x['sha256'] for x in s['documents']} for s in (previous,current)]
    return {'source_url':current['source_url'],'compared_at':current['retrieved_at'],
            'html_changed':previous['announcement_sha256']!=current['announcement_sha256'],
            'changed_files':[name for name in sorted(before.keys() | after.keys()) if before.get(name)!=after.get(name)]}
