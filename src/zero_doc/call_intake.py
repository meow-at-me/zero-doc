"""Read public IRIS announcements without login; retain provenance and bounded files."""
import hashlib
from http.cookiejar import CookieJar
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
from datetime import datetime, timezone
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPCookieProcessor, HTTPRedirectHandler
import zipfile
from lxml import html
from .package import ZeroDocError

LIMIT = 32 * 1024 * 1024
SUFFIXES = {'.pdf', '.hwp', '.hwpx', '.docx', '.xlsx', '.zip', '.txt'}
ATTACHMENT = re.compile(r"^javascript:f_bsnsAncm_downloadAtchFile\('([^']+)','([^']+)','([^']+)'\s*,\s*'([0-9]+)'\);?$")


def iris_url(url):
    p = urlsplit(url)
    if p.scheme != 'https' or p.hostname != 'www.iris.go.kr' or p.port not in (None, 443) or p.username or p.password:
        raise ZeroDocError('unsupported_source_url', '공식 https://www.iris.go.kr 공개 공고 주소를 사용하세요.', 2)
    return url


class IrisRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        iris_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _fetch(opener, url, referer=None):
    headers = {'User-Agent': 'Mozilla/5.0 (zero-doc public-call collector)'}
    if referer:
        headers['Referer'] = referer
    with opener.open(Request(iris_url(url), headers=headers), timeout=30) as response:
        iris_url(response.url)
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ZeroDocError('download_limit', '첨부파일 32 MiB 제한을 초과했습니다.', 2)
        return data


def attachment_links(page):
    tree = html.fromstring(page)
    found = []
    for link in tree.xpath('//a[@href]'):
        match = ATTACHMENT.fullmatch(link.get('href', ''))
        if not match:
            continue
        doc_id, file_id, name, size = match.groups()
        found.append({'name': name, 'advertised_bytes': int(size),
                      'url': 'https://www.iris.go.kr/comm/file/fileDownload.do?' +
                             urlencode({'atchDocId': doc_id, 'atchFileId': file_id})})
    if not found:
        raise ZeroDocError('attachments_not_found', '공개 첨부 목록을 찾지 못했습니다. 로그인·사이트 변경·주소를 확인하세요.', 3)
    if len(found) > 40:
        raise ZeroDocError('download_limit', '공고당 첨부파일은 최대 40개입니다.', 2)
    return found


def search_calls(query, page=1, status='ancmIng'):
    if not isinstance(query,str) or not 1 <= len(query.strip()) <= 150 or not 1 <= page <= 1000 or status not in ('ancmPre','ancmIng','ancmEnd'):
        raise ZeroDocError('invalid_search','검색어·페이지·접수 상태를 확인하세요.',2)
    url = 'https://www.iris.go.kr/contents/retrieveBsnsAncmBtinSituListView.do?' + urlencode(
        {'bsnsTl':query.strip(),'pageIndex':page,'ancmPrg':status})
    opener = build_opener(HTTPCookieProcessor(CookieJar()), IrisRedirect())
    doc = html.fromstring(_fetch(opener,url))
    if not doc.xpath('//form[@id="bsnsAncmBtinSituListForm"]'):
        raise ZeroDocError('search_unavailable','IRIS 검색 목록을 확인할 수 없습니다.',3)
    results = []
    for anchor in doc.xpath('//strong[@class="title"]/a[@onclick]'):
        match = re.search(r"ListForm_view\('(\d+)','(ancmIng|ancmPre|ancmEnd)'\)",anchor.get('onclick'))
        title = anchor.text_content().strip()
        if match and match[2]==status and query.strip().casefold() in title.casefold():
            results.append({'title':title, 'url':'https://www.iris.go.kr/contents/retrieveBsnsAncmView.do?'+
                            urlencode({'ancmId':match[1],'ancmPrg':match[2]})})
    return {'query':query,'source_url':url,'page':page,'results':results}


def _filename(name):
    # Files are indexed, never executable or browser-supplied paths.
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .')
    if not name or len(name) > 180 or Path(name).suffix.lower() not in SUFFIXES:
        raise ZeroDocError('unsupported_attachment', '지원하지 않는 첨부파일 이름 또는 형식입니다.', 3)
    return name


def _verify_file(path):
    with path.open('rb') as stream:
        magic = stream.read(8)
    suffix = path.suffix.lower()
    valid = (suffix == '.pdf' and magic.startswith(b'%PDF-') or
             suffix == '.hwp' and magic == bytes.fromhex('d0cf11e0a1b11ae1') or
             suffix in {'.hwpx', '.docx', '.xlsx', '.zip'} and zipfile.is_zipfile(path) or
             suffix == '.txt')
    if not valid:
        raise ZeroDocError('invalid_attachment', '파일 형식이 다릅니다. 오류·로그인 페이지는 첨부파일로 저장하지 않습니다.', 3)


def unpack_documents(archive, destination):
    """No recursive ZIP execution/extraction; reject paths and links before writing."""
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        if len(entries) > 150 or sum(i.file_size for i in entries) > 128 * 1024 * 1024:
            raise ZeroDocError('archive_limit', '첨부 ZIP의 파일 수 또는 크기 제한을 초과했습니다.', 2)
        selected = []
        for i in entries:
            p = PurePosixPath(i.filename)
            if p.is_absolute() or '..' in p.parts or '\\' in i.filename or ':' in i.filename or stat.S_ISLNK(i.external_attr >> 16) or i.flag_bits & 1:
                raise ZeroDocError('unsafe_archive', '위험한 경로·링크·암호화 ZIP은 해제하지 않습니다.', 2)
            if not i.is_dir() and p.suffix.lower() in SUFFIXES - {'.zip'}:
                if i.file_size > LIMIT:
                    raise ZeroDocError('archive_limit', 'ZIP 내부 파일 크기 제한을 초과했습니다.', 2)
                selected.append(i)
        destination.mkdir()
        records = []
        for index, entry in enumerate(selected, 1):
            name = PurePosixPath(entry.filename).name
            if not entry.flag_bits & 0x800:
                try:
                    name = name.encode('cp437').decode('cp949')
                except (UnicodeError, LookupError):
                    pass
            path = destination / f'{index:02d}_{_filename(name)}'
            path.write_bytes(z.read(entry))
            _verify_file(path)
            records.append({'file': path.name, 'archive_member': entry.filename, 'display_name': name,
                            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size})
        return records


def collect_call(url, output_dir):
    iris_url(url)
    if urlsplit(url).path != '/contents/retrieveBsnsAncmView.do':
        raise ZeroDocError('unsupported_source_url', 'IRIS 사업공고 상세 주소를 사용하세요.', 2)
    output = Path(output_dir).absolute()
    if output.exists() or output.is_symlink():
        raise ZeroDocError('output_exists', '새 수집 폴더를 지정하세요.', 2)
    if not output.parent.is_dir():
        raise ZeroDocError('invalid_output', '상위 폴더가 없습니다.', 2)
    opener = build_opener(HTTPCookieProcessor(CookieJar()), IrisRedirect())
    with tempfile.TemporaryDirectory(prefix='zero_doc_call_') as temp:
        work = Path(temp)
        page = _fetch(opener, url)
        links = attachment_links(page)
        (work / 'announcement.html').write_bytes(page)
        total = len(page)
        records = []
        extracted_bytes = 0
        for index, link in enumerate(links, 1):
            if link['advertised_bytes'] > LIMIT:
                raise ZeroDocError('download_limit', '첨부파일 크기 제한을 초과했습니다.', 2)
            path = work / f'{index:02d}_{_filename(link["name"])}'
            data = _fetch(opener, link['url'], url)
            if len(data)!=link['advertised_bytes']:
                raise ZeroDocError('attachment_size_changed','첨부 크기가 공고 목록과 다릅니다. 수집을 다시 실행하세요.',2)
            total += len(data)
            if total > 128 * 1024 * 1024:
                raise ZeroDocError('download_limit', '공고 다운로드 합계 128 MiB 제한을 초과했습니다.', 2)
            path.write_bytes(data)
            _verify_file(path)
            record = {**link, 'file': path.name, 'bytes': len(data),
                      'sha256': hashlib.sha256(data).hexdigest(), 'members': []}
            if path.suffix.lower() == '.zip':
                directory = work / f'{index:02d}_extracted'
                record['members'] = [{**r, 'file': directory.name + '/' + r['file']}
                                     for r in unpack_documents(path, directory)]
                extracted_bytes += sum(r['bytes'] for r in record['members'])
                if extracted_bytes > 128*1024*1024:
                    raise ZeroDocError('archive_limit','전체 압축 해제 용량이 128 MiB를 초과합니다.',2)
            records.append(record)
        report = {'schema_version': '1', 'status': 'collected', 'source_url': url,
                  'retrieved_at': datetime.now(timezone.utc).isoformat(),
                  'announcement_sha256': hashlib.sha256(page).hexdigest(), 'attachments': records,
                  'checks': {'current_revision': 'not_checked', 'eligibility': 'not_checked'},
                  'reuse': 'Local analysis only; redistribution rights not established.'}
        (work / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        output.mkdir()
        try:
            for item in work.iterdir():
                if item.is_dir():
                    shutil.copytree(item, output / item.name)
                else:
                    shutil.copyfile(item, output / item.name)
        except Exception:
            shutil.rmtree(output)
            raise
    return report
