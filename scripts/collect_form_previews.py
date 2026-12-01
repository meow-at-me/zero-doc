"""Build source-only preview boards; no generated sample documents are included."""
from pathlib import Path
import json
import shutil
import hashlib
import pymupdf

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'references/downloads/collection-20261112'
OUT.mkdir(parents=True,exist_ok=True)
shutil.copyfile(OUT/'official-form1-original-preview/page-001.png',OUT/'04-official-form1.png')
shutil.copyfile(ROOT/'tmp/qa-form/reference-preview/page-001.png',OUT/'05-official-form2.png')

school_url='https://geumdang.hs.jne.kr/data/attach_data/goheung/geumdang_hs/k2board/na/bbs_62392/ntt_1800346256/doc_8ba0ve134%3Dbdv72%3D41v41%3D93v53%3D2d8ev3796v421d_v323.pdf'
manual_url='https://mhc.cbe.go.kr/upload/hp-use/na/bbs_1327/2026/02/6BC12A21-9946-0F65-7730-87DEF2AF29B5.pdf'
items=[
 ('01-geumdang-notice','금당고등학교 가정통신문','2024 / 참가 희망 조사 / 원본 37쪽',school_url,'geumdang_notice_2024.pdf',37,'학교 배포 운영계획의 가정통신문 서식'),
 ('02-daewol-notice','대월초등학교 가정통신문','2023 / 현장체험학습 정산 / 원본 1쪽','https://i-daewol.icees.kr/boardCnts/fileDown.do?fileSeq=abaae685be31b312b8304d9036845483','daewol_notice_2023.pdf',1,'학교에서 실제 발행한 정산 안내'),
 ('03-cbe-notice-form','충북교육청 가정통신문 예시','2026 / 장소·동의율 조사 / 원본 90쪽',manual_url,'cbe_fieldtrip_manual_2026.pdf',90,'공식 운영 매뉴얼의 편집용 예시 서식'),
 ('04-official-form1','행정안전부 별지 제1호 기안문','대외 발신용 / 원본 HWP의 한글 출력','https://www.law.go.kr/LSW/flDownload.do?gubun=&flSeq=137303605&bylClsCd=110202','../../../src/zero_doc/assets/official_letter_original.hwp',1,'법령 별지 원본, 생성 샘플 아님'),
 ('05-official-form2','행정안전부 별지 제2호 기안문','내부결재용 / 원본 HWP의 한글 출력','https://www.law.go.kr/LSW/flDownload.do?gubun=&flSeq=137303609&bylClsCd=110202','../../../src/zero_doc/assets/simple_draft_original.hwp',1,'법령 별지 원본, 생성 샘플 아님'),
 ('06-government-plan','경기지방중기청 추진계획','2025 / 1사·1시장 협력 / 원본 1쪽','https://www.mss.go.kr/site/gyeonggi/ex/bbs/View.do?bcIdx=1056426&cbIdx=247','../mss_market_plan.pdf',1,'실제 사업 추진계획, 빈 서식과 구분'),
 ('07-grant-form','중기부 창업기업 사업계획서','2026 / 첨단제조 스케일업 / 원본 2쪽','https://www.mss.go.kr/site/smba/ex/bbs/View.do?bcIdx=1069575&cbIdx=310','../mss_startup_application.pdf',2,'공고에 첨부된 실제 신청 양식'),
 ('08-school-plan','금당고등학교 운영계획','2024 / 현장체험학습 / 원본 2쪽',school_url,'geumdang_notice_2024.pdf',2,'학교 실제 운영계획 본문'),
]

manifest=[]
for stem,title,subtitle,url,source,page,kind in items:
    source_path=(OUT/source).resolve()
    manifest.append({'id':stem,'title':title,'description':subtitle,'source_url':url,
        'source_file':str(source_path.relative_to(ROOT)),'source_page':page,
        'preview_file':str((OUT/(stem+'.png')).relative_to(ROOT)),
        'source_sha256':hashlib.sha256(source_path.read_bytes()).hexdigest(),
        'kind':kind,'reviewed_at':'2026-11-12',
        'reuse_status':'법령 별지 외에는 제품 번들 수정·재배포 조건 추가 확인 필요. 현재 로컬 자료 수집·비교 목적.'})
(OUT/'collection.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')

for filename,title,indexes in [
    ('school-notices','실제 학교 및 교육청 가정통신문',range(3)),
    ('official-forms','법령에 수록된 기안문 원본',range(3,5)),
    ('plans-and-applications','실제 업무계획과 사업 신청 서식',range(5,8))]:
    selected=[items[i] for i in indexes];count=len(selected)
    doc=pymupdf.open();page=doc.new_page(width=600*count,height=960)
    page.insert_font(fontname='malgun',fontfile='C:/Windows/Fonts/malgun.ttf')
    page.insert_text((22,36),title,fontname='malgun',fontsize=23)
    for i,(stem,caption,subtitle,*_) in enumerate(selected):
        left=600*i+18
        page.insert_text((left,77),stem[:2]+'. '+caption,fontname='malgun',fontsize=18)
        page.insert_text((left,103),subtitle,fontname='malgun',fontsize=13)
        box=pymupdf.Rect(left,122,left+560,920)
        page.draw_rect(box,color=(0.8,0.8,0.8),width=0.6)
        page.insert_image(box,filename=str(OUT/(stem+'.png')),keep_proportion=True)
    doc.save(OUT/(filename+'.pdf'))
    page.get_pixmap(matrix=pymupdf.Matrix(1,1)).save(OUT/(filename+'.png'))
    doc.close()
print('Collected 8 source-page previews; three source-only boards and collection.json created.')
