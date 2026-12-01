"""Printable public-service examples. All institutions, decisions and figures are fictional."""

from pathlib import Path
import argparse
import json
import shutil
import tempfile

from zero_doc.authoring_pipeline import run_authoring_pipeline

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/public-work-examples'


def table(title, headers, *rows):
    return title, headers, rows


CASES = {
    '01': (
        '공문',
        '무인반납함 임시 이전에 따른 안내 협조 요청',
        'official_letter',
        [
            '하늘마루시립도서관은 출입구 포장 공사 기간에 무인반납함을 동쪽 주차장 입구로 옮깁니다. 각 분관에서는 아래 일정에 맞춰 이용자에게 변경 장소를 안내해 주시기 바랍니다.',
            table(
                '협조 사항',
                ['구분', '처리 내용'],
                ['11월 25일까지', '누리집의 반납 위치 안내를 수정하고 기존 반납함에 약도를 부착'],
                ['11월 26일~12월 4일', '야간 반납은 동쪽 주차장 입구에서 접수'],
                ['12월 5일', '정문 반납함 운영 재개 후 임시 안내문 철거'],
            ),
            '각 분관 자료실 담당자는 안내문 부착 사진 1장을 11월 25일 17시까지 시립도서관 자료운영팀에 내부메일로 보내 주시기 바랍니다.',
        ],
    ),
    '02': (
        '공문',
        '순회 기록물 정리 교육 참석자 추천 요청',
        'official_letter',
        [
            '하늘마루시 기록관에서 종이 기록물 인계 실습을 진행합니다. 각 행정복지센터에서는 올해 인계 업무를 처음 맡은 담당자 1명을 추천해 주시기 바랍니다.',
            table(
                '교육 및 회신 안내',
                ['항목', '내용'],
                ['교육 일시', '2026년 12월 3일 14:00~16:00'],
                ['장소', '시청 별관 2층 기록교육실'],
                ['회신 기한', '11월 26일 18:00까지 기록관으로 전자문서 회신'],
            ),
            '회신 본문에 소속·성명·업무용 내선번호를 적어 주십시오. 실습에는 기록관에서 제공하는 견본철을 사용하므로 실제 민원 서류는 가져오지 않으셔도 됩니다.',
        ],
    ),
    '03': (
        '공고문',
        '겨울 생활공방 입주팀 모집 공고',
        'notice',
        [
            '하늘마루시 생활문화센터는 주민에게 제작 과정을 공개할 공예팀 4팀을 모집합니다. 선정된 팀은 2027년 1월부터 3월까지 공동작업대 1면을 무료로 사용합니다.',
            table(
                '모집 일정',
                ['구분', '일정 및 방법'],
                ['신청', '2026년 12월 1~10일 17시까지 센터 1층 운영실 방문'],
                ['제출 자료', '팀 소개 1쪽, 작품 사진 3장, 주민 체험 수업안 1부'],
                ['결과 안내', '12월 18일 센터 게시판 공고 및 신청팀 개별 안내'],
            ),
            '신청 대상은 하늘마루시에서 활동하는 2인 이상 공예팀입니다. 공개수업 계획 40점, 공간 활용 계획 30점, 운영 가능성 30점으로 심사합니다.',
            '선정팀은 월 1회 공개수업을 열며 재료와 소형 공구를 준비합니다. 대형 전열기구는 반입할 수 없습니다. 문의는 생활문화센터 운영실에서 받습니다.',
        ],
    ),
    '04': (
        '공고문',
        '마을기록 사진 기증 신청 공고',
        'notice',
        [
            '하늘마루시 기록관은 옛 돌샘시장과 강변 나루터의 변화를 담은 사진을 수집합니다. 1980년부터 2005년 사이 촬영한 거리·상점·생활 사진을 소장한 분은 신청해 주십시오.',
            table(
                '신청 절차',
                ['단계', '안내'],
                ['신청서 접수', '2026년 12월 1~18일 기록관 안내데스크에서 접수'],
                ['자료 확인', '사진 사본, 촬영 시기와 장소, 소장 경위를 함께 검토'],
                ['기증 협의', '12월 28일까지 신청자에게 개별 연락 후 인수 일정 조정'],
            ),
            '접수할 때는 사본만 제출해 주십시오. 원본 인수와 공개 범위는 선정 후 기증자와 협의해 서면으로 정합니다.',
            '촬영자나 사진 속 인물의 공개 동의가 불분명하면 신청서에 표시해 주십시오. 전시 사용 여부는 별도로 확인합니다.',
        ],
    ),
    '05': (
        '내부보고서',
        '작은도서관 야간 연장 운영 결과보고',
        'public_report',
        [
            '돌샘작은도서관의 10월 야간 시범운영 결과, 목요일 이용자가 수요일보다 두 배 많았습니다. 다음 분기에는 목요일에 한해 20시까지 운영하는 안을 건의합니다.',
            table(
                '야간 이용 실적',
                ['구분', '운영 횟수', '18시 이후 방문'],
                ['수요일', '4회', '48명'],
                ['목요일', '4회', '96명'],
                ['합계', '8회', '144명'],
            ),
            '평균 방문은 수요일 12명, 목요일 24명이었습니다. 목요일에는 인근 돌봄교실이 끝난 뒤 어린이와 보호자가 함께 방문한 사례가 많았습니다.',
            '다음 분기 목요일 12회 운영에 필요한 보조 인력비는 72만 원입니다. 회당 6만 원을 기준으로 산정했습니다. 승인 후 운영팀이 12월 15일까지 근무표를 확정합니다.',
        ],
    ),
    '06': (
        '내부보고서',
        '민원실 대기표 발권기 교체안 검토',
        'public_report',
        [
            '민원안내팀은 본관 발권기 2대 중 급지 장애가 반복되는 1대만 교체할 것을 건의합니다. 9~10월 접수한 장애 11건 가운데 9건이 출입구 쪽 기기에서 발생했습니다.',
            table(
                '처리안 비교',
                ['대안', '당장 필요한 비용', '운영 영향'],
                ['급지부 수리', '38만 원', '수리 기간 3일간 1대만 운영'],
                ['출입구 기기 교체', '125만 원', '정규 업무 종료 후 설치 가능'],
                ['2대 모두 교체', '250만 원', '정상 작동 중인 기기도 교체'],
            ),
            '수리비는 낮지만 같은 기기가 지난 6월에도 급지부 수리를 받았습니다. 안쪽 기기는 장애 2건 모두 용지 재장착으로 복구돼 유지할 수 있습니다.',
            '125만 원 집행을 승인하면 자산관리팀이 납품 일정을 잡고 민원안내팀이 설치 다음 날 대기번호 연동을 시험합니다.',
        ],
    ),
    '07': (
        '회의록',
        '돌샘시장 배송차량 진입시간 조정 회의록',
        'notice',
        [
            '2026년 11월 17일 10:00~10:45, 돌샘시장 상인회 회의실에서 교통행정팀장 주재로 회의를 열었다. 시장관리 담당자, 상인회 배송반장, 보행환경 담당자가 참석했고 시장관리 담당자가 기록했다.',
            '상인회는 아침 신선식품 입고가 9시를 넘기는 점포가 있다고 설명했다. 보행환경 담당자는 통학 시간에 맞춰 시장 동문 앞 회차를 줄이자고 제안했다.',
            '12월 1일부터 2주간 동문 배송차량의 진입을 07:00~08:20으로 조정한다. 늦게 도착한 물량은 서문 하역장에서 손수레로 옮긴다. 상시 적용 여부는 시범운영 뒤 결정한다.',
            table(
                '후속 조치',
                ['담당', '할 일', '기한'],
                ['시장관리팀', '동문과 서문에 하역 동선도 게시', '11월 27일'],
                ['상인회 배송반', '점포별 납품기사에게 변경 시간 전달', '11월 30일'],
                ['교통행정팀', '동문 회차 건수와 서문 대기시간 집계', '12월 15일'],
            ),
            '다음 회의는 12월 17일 10시로 정했다. 참석자는 시범기간에 접수한 불편 사례를 한 건씩 가져오기로 했다.',
        ],
    ),
    '08': (
        '회의록',
        '공유회의실 예약 취소 기준 협의 회의록',
        'notice',
        [
            '2026년 11월 18일 14:00~14:50 시청 별관 회의실에서 공간운영팀장, 예약 담당자, 시설관리 담당자, 주민대표 2명이 참석했다. 기록은 공간운영팀 예약 담당자가 맡았다.',
            '당일 취소로 빈 회의실이 생겨도 대기자에게 연락할 시간이 없다는 의견을 검토했다. 주민대표는 돌봄 등으로 일정이 바뀔 수 있어 최초 취소에 바로 이용 제한을 두는 것은 과하다고 말했다.',
            '참석자들은 예약 전날 16시에 확인 문자를 보내고, 취소가 접수되면 대기 순서대로 안내하는 방식을 한 달간 시험하기로 했다. 당일 취소에 대한 이용 제한은 이번 시범기간에 도입하지 않는다.',
            table(
                '담당별 실행 일정',
                ['담당', '조치', '완료일'],
                ['예약 담당자', '확인 문자와 취소 안내 문구 작성', '11월 24일'],
                ['시설관리 담당자', '현장 안내판 교체', '11월 30일'],
                ['공간운영팀장', '12월 취소 건수와 대기자 이용 건수 비교', '1월 8일'],
            ),
            '대기자 연락을 몇 분 간격으로 시도할지는 미결 사항이다. 예약 담당자가 첫 주의 실제 응답 시간을 기록해 다음 회의에 보고한다.',
        ],
    ),
    '09': (
        '가정통신문',
        '겨울방학 도서관 책꾸러미 신청 안내',
        'school_notice',
        [
            '하늘마루샘초등학교 도서관에서 겨울방학 책꾸러미를 빌려드립니다. 희망하는 학생은 12월 11일까지 학급 신청함에 읽고 싶은 주제를 적어 넣어 주세요.',
            table(
                '대출 안내',
                ['구분', '내용'],
                ['대상과 수량', '1~3학년 희망 학생 30명, 학생당 책 3권'],
                ['수령', '12월 21~22일 점심시간, 학교도서관'],
                ['반납', '2027년 2월 5일까지 학교도서관 반납함'],
            ),
            '주제는 동물, 우주, 옛이야기 가운데 하나를 고를 수 있습니다. 같은 주제에 신청이 몰리면 담당 사서가 비슷한 난이도의 다른 책을 학생과 함께 고릅니다.',
            '신청자가 30명을 넘으면 학년별로 추첨하며, 선정 여부는 12월 16일 담임교사를 통해 알려드립니다. 수령이 어려워지면 학교도서관에 미리 말씀해 주세요.',
        ],
    ),
    '10': (
        '가정통신문',
        '4학년 마을 소리 채집 체험 안내',
        'school_notice',
        [
            '하늘마루샘초등학교 4학년은 12월 9일 학교 주변을 걸으며 바람, 물, 발걸음 소리를 녹음합니다. 학교에서 녹음기를 준비하므로 휴대전화를 가져올 필요가 없습니다.',
            table(
                '당일 일정',
                ['시간', '활동'],
                ['09:00~09:30', '교실에서 녹음기 사용과 짝 활동 연습'],
                ['09:30~10:40', '담임 인솔로 돌샘천 산책로에서 소리 채집'],
                ['10:40~11:30', '귀교 후 소리 지도를 만들고 녹음 파일 정리'],
            ),
            '운동화와 따뜻한 겉옷, 물을 준비해 주세요. 참가비는 없습니다. 비가 오면 같은 시간에 교내에서 활동합니다. 사람의 대화는 녹음하지 않습니다.',
            '보호자께서는 아래 동의서를 12월 4일까지 담임교사에게 제출해 주세요. 교외 활동에 참여하지 않는 학생은 학교도서관에서 교사와 함께 소리 분류 활동을 합니다.',
        ],
    ),
    '11': (
        '사업제안서',
        '우산 수선 순회창구 시범사업 제안',
        'public_report',
        [
            '하늘마루시 자원순환팀은 고장 난 우산을 동네에서 고칠 수 있도록 순회창구 6회 운영을 제안합니다. 수리비를 들이기 어려워 버리는 생활용품을 줄일 수 있는지 먼저 확인하려는 사업입니다.',
            table(
                '운영 설계',
                ['항목', '제안 내용'],
                ['기간과 장소', '2027년 3~5월, 동 행정복지센터 3곳에서 각 2회'],
                ['접수', '회당 20개, 현장 접수 시 파손 부위와 수령 방법 기록'],
                ['수선 범위', '살대·손잡이·끝마개 교체. 원단 전체 교체는 제외'],
            ),
            '예산 요청액은 360만 원입니다. 수선 인력 6회에 180만 원, 부품 구입에 120만 원, 장비 운반과 안내물에 60만 원을 편성합니다.',
            '접수 120개 중 90개 이상을 수리해 반환하는 것이 목표입니다. 수선 불가 사유와 건당 비용을 함께 집계해 6월에 계속 운영 여부를 결정합니다.',
        ],
    ),
    '12': (
        '사업제안서',
        '찾아가는 작은 전시 순환 대여 사업 제안',
        'public_report',
        [
            '하늘마루문화재단은 전시장이 먼 외곽 마을을 위해 액자형 사진 전시를 빌려주는 사업을 제안합니다. 첫해에는 마을회관 4곳에서 같은 전시를 순서대로 열어 운송과 관리에 필요한 비용을 확인합니다.',
            table(
                '추진 일정',
                ['시기', '실행 내용', '결과물'],
                ['2027년 2월', '공개 사용에 동의한 사진 12점 선정', '작품 목록과 사용 동의 기록'],
                ['3월', '액자·설명문 제작 및 순회 동선 확정', '대여 세트 1식'],
                ['4~7월', '회관별 4주 전시, 인수 시 상태 확인', '운영일지 4부'],
            ),
            '총사업비 480만 원은 인화·액자 240만 원, 운송·설치 160만 원, 설명문·관람 의견지 제작 80만 원으로 나눕니다.',
            '재단은 설치와 작품 회수를 맡고 회관 운영자는 주 1회 액자 상태를 확인합니다. 관람 인원과 훼손·분실 건수를 기록해 다음 연도 대여 단가와 필요 수량을 산정합니다.',
        ],
    ),
}


def draft_for(key):
    category, title, form, items = CASES[key]
    lines = [title]
    if category == '공문':
        lines += [
            '발신기관: 하늘마루시 (작성 예시)',
            '발신 명의: 하늘마루시장',
            '수신: ' + ('시립도서관 각 분관장' if key == '01' else '각 동 행정복지센터장'),
        ]
    blocks = []
    for item in items:
        if isinstance(item, str):
            lines.append(item)
            blocks.append(dict(kind='paragraph', text=item, source_lines=[len(lines)]))
        else:
            caption, headers, rows = item
            lines.append(caption + '　' + '　'.join(headers))
            refs = [len(lines)]
            data = []
            for row in rows:
                lines.append('　'.join(row))
                refs.append(len(lines))
                data.append(dict(cells=row, source_lines=[len(lines)]))
            blocks.append(
                dict(kind='table', text=caption, source_lines=refs, table=dict(headers=headers, rows=data))
            )
    return '\n'.join(lines), dict(document_type=category, title=title, blocks=blocks, needs_input=[])


def publish(key, title, category, work, report):
    import pymupdf

    if report['status'] == 'failed' or report['rendering'].get('checks', {}).get('pdf_reopen') != 'pass':
        raise RuntimeError(
            (
                key,
                report.get('output_review'),
                report.get('layout_review'),
                report['rendering'].get('message'),
            )
        )
    dest = OUT / key
    dest.mkdir(parents=True, exist_ok=True)
    name = title + Path(report['result']).suffix
    shutil.copyfile(work / report['result'], dest / name)
    pdf = dest / (title + '.pdf')
    shutil.copyfile(work / 'preview/document.pdf', pdf)
    images = []
    with pymupdf.open(pdf) as doc:
        for page in doc:
            if not page.get_text().strip():
                raise ValueError(f'{key} blank page {page.number+1}')
            p = dest / f'page-{page.number+1:02}.png'
            page.get_pixmap(matrix=pymupdf.Matrix(1.45, 1.45)).save(p)
            images.append(p.name)
    meta = dict(
        id=key,
        category=category,
        title=title,
        editable=name,
        pdf=pdf.name,
        pages=images,
        review=report.get('output_review', {}).get('status'),
        layout=report.get('layout_review', {}).get('status'),
    )
    (dest / 'document.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    print(key, category, len(images), meta['review'], flush=True)


def build(key):
    if key in ('13', '14'):
        research(key)
        return
    category, title, form, _ = CASES[key]
    with tempfile.TemporaryDirectory(prefix='zero_doc_examples_') as folder:
        work = Path(folder) / 'document'
        text, draft = draft_for(key)
        report = run_authoring_pipeline(
            text, work, form=form, output_format='docx' if int(key) % 2 else 'hwp', edited_draft=draft
        )
        publish(key, title, category, work, report)


def research(key):
    from zero_doc.package import Package
    from zero_doc.proposal_author import write_proposal

    previous = ROOT / 'output/iris-review'
    template = previous / 'template.hwpx'
    contract = json.loads((previous / 'sample-proposal/contract.json').read_text(encoding='utf-8'))
    if key == '13':
        title = '공공도서관 예약자료 수령 방식 연구'
        english = 'Library Pickup Options'
        investigator, office = '이예시', '지역문화연구실'
        total, salary = 36000, 24000
        objective = '수령 기한과 알림 시점 중 어느 요소가 예약자료 미수령에 더 큰 영향을 주는지 확인한다.'
        summary = '분관 3곳의 예약 기록을 비교하고 신청자에게 수령 방식을 선택하게 해 미수령률과 보관 일수를 측정한다.'
        need = '예약자가 책을 찾으러 오지 않으면 다음 대기자의 차례도 늦어진다. 보관 기한을 늘리면 수령 기회는 늘지만 대기일이 길어질 수 있다.'
        scope = '예약번호를 임시 식별값으로 바꾼 뒤 알림 발송일, 수령일, 반납 처리일만 집계한다. 연체 및 대출 이력은 수집하지 않는다.'
        method = '첫 두 달은 분관별 기준값을 구한다. 이후 알림 시점이 다른 기간을 교차 운영하고 휴관일과 공휴일을 제외한 수령 가능 일수로 보정한다.'
        output = '분관이 예약 대기일과 미수령률을 함께 보고 보관 기한을 정할 수 있도록 운영표와 알림 문안을 제공한다.'
        measure = '주 지표는 예약 100건당 미수령 건수이며, 보조 지표는 다음 예약자의 평균 대기일이다.'
        first, second = '예약 기록 분석', '알림 비교 실험'
    else:
        title = '공공체육관 대기자 배정 방식 연구'
        english = 'Sports Hall Waitlist Design'
        investigator, office = '한예시', '생활체육연구실'
        total, salary = 42000, 28000
        objective = (
            '취소된 시간대를 더 많이 이용할 수 있도록 하면서도 대기 순번을 설명할 수 있는 배정 방식을 찾는다.'
        )
        summary = '체육관 2곳의 빈 시간대를 분석하고, 순번 안내와 희망 시간대 사전 등록 방식을 모의 배정해 이용 확정률을 비교한다.'
        need = '이용 직전 취소가 발생하면 대기자가 있어도 빈 코트로 남는 경우가 있다. 응답 시간을 줄이는 조치가 야간 근무자에게 불리한지도 살펴야 한다.'
        scope = '취소 시각, 희망 시간대, 안내 횟수, 확정 여부를 분석한다. 참가자 연락처는 운영기관이 보관하고 연구진에는 집계값만 제공한다.'
        method = '동일한 취소 사례를 두 방식으로 모의 배정한다. 평일 저녁과 주말을 나눠 실제 이용으로 이어진 비율과 평균 안내 횟수를 비교한다.'
        output = (
            '대기자 응답 시간을 정하는 기준표, 순번 안내 화면 예시, 현장 담당자의 이의 접수 절차를 완성한다.'
        )
        measure = '주 지표는 취소 시간대 100건당 재배정 건수다. 시간대별 대기 순번 이탈과 응답 기회 차이도 함께 기록한다.'
        first, second = '취소 기록 분석', '순번 모의 배정'
    org = '하늘마루정책연구원 (가상)'
    dates = '2027.01.01 ~ 2027.06.30 (6개월)'
    values = {
        22: title,
        24: english,
        27: org,
        31: investigator,
        33: '책임연구원',
        44: f'{total*1000:,}',
        47: dates,
        52: '1',
        54: '0',
        56: '1',
        84: '과제명 : ' + title,
        116: '국문 : ' + title,
        117: '영문 : ' + english,
        120: office,
        123: investigator,
        126: dates,
        128: f'{total:,} (천원)',
        130: '연구내용 · ' + summary,
        158: need,
        162: objective,
        163: measure,
        170: scope,
        176: method,
        177: '3월 말에 현황과 설계안을 중간보고한다. 6월 초에 최종보고서 초안을 공유하고 현장 의견을 반영해 6월 말 인쇄본을 제출한다.',
        184: output,
        185: '운영 담당자와 이용자 대표가 제안한 절차를 따라 해 보고, 설명이 불분명한 항목을 고쳐 현장에 배포한다.',
        211: '총괄',
        212: title,
        214: '1',
        218: '1',
        223: '1',
        224: '1',
        225: '하늘마루정책연구원',
        226: investigator,
        229: '1',
        233: '1',
        238: '1',
        239: '1',
        248: investigator,
        273: '2017~2019',
        274: '대학원 졸업',
        275: '석사',
        276: '하늘마루대 (가상)',
        277: '행정학',
        288: '2020~현재',
        289: '하늘마루정책연구원',
        290: '책임연구원',
        291: office,
        308: '해당 없음',
        324: '해당 없음',
        352: '해당 없음',
        400: '해당 없음',
        448: investigator,
        449: office,
        450: '책임연구원',
        451: '석사',
        452: '2019',
        453: '행정학',
        454: '하늘마루대',
        499: '초청 계획 없음',
        546: first,
        547: investigator,
        548: '●',
        549: '●',
        550: '●',
        560: f'{total//2:,}',
        561: '중간보고',
        562: second,
        563: investigator,
        567: '●',
        568: '●',
        569: '●',
        576: f'{total//2:,}',
        577: '최종보고',
        579: '15',
        580: '30',
        581: '50',
        582: '70',
        583: '85',
        584: '100',
        632: f'{salary:,}',
        716: f'{total-salary:,}',
        804: '참여기업 없음',
        820: '0',
        821: '0',
        822: '0',
    }
    email = 'library@example.org' if key == '13' else 'sports@example.org'
    values.update(
        {
            42: email,
            254: email,
            63: f'신청인(연구책임자)  {investigator}  (직인생략)',
            68: '주관연구기관  하늘마루정책연구원  (직인생략)',
        }
    )
    nodes = {n['id']: n['text'] for n in Package(template).inspect()['nodes']}
    contract['fields'] = [{'node_id': f'p-{i:04}', 'expected_text': nodes[f'p-{i:04}']} for i in values]
    contract['compact_body_spacing'] = True
    contract['section_limits'] = [{'first': need, 'last': values[185], 'max_pages': 1}]
    facts = '\n'.join(f'p-{i:04} = {val}' for i, val in values.items())
    with tempfile.TemporaryDirectory(prefix='zero_doc_research_examples_') as folder:
        work = Path(folder) / 'document'
        report = write_proposal(template, contract, facts, work, 'hancom')
        publish(key, title, '연구개발계획서', work, report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('ids', nargs='+')
    for key in parser.parse_args().ids:
        build(key)
