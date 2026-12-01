"""Visual evidence boards using only already-rendered audit page images."""
from pathlib import Path
import math
import pymupdf

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'examples/collection_audit/evidence';OUT.mkdir(exist_ok=True)


def board(name,title,entries,cols):
    width=cols*360;height=80+math.ceil(len(entries)/cols)*530
    doc=pymupdf.open();page=doc.new_page(width=width,height=height)
    page.insert_font(fontname='malgun',fontfile='C:/Windows/Fonts/malgun.ttf')
    page.insert_text((16,34),title,fontname='malgun',fontsize=20)
    for i,(label,path) in enumerate(entries):
        left=(i%cols)*360+10;top=70+(i//cols)*530
        page.insert_text((left,top),label,fontname='malgun',fontsize=13)
        rect=pymupdf.Rect(left,top+12,left+340,top+495)
        page.draw_rect(rect,color=(.75,.75,.75),width=.5)
        page.insert_image(rect,filename=str(path),keep_proportion=True)
    doc.save(OUT/(name+'.pdf'));page.get_pixmap().save(OUT/(name+'.png'));doc.close()


grant=ROOT/'examples/collection_audit/run1/07-grant-form'
board('grant-native','사업계획서 원본 한글 출력 10쪽',[(f'원본 {i}쪽',grant/'baseline'/f'page-{i:03d}.png') for i in range(1,11)],5)
board('grant-word','같은 사업계획서의 DOCX 변환 후 Word 출력 18쪽',[(f'Word {i}쪽',grant/'word'/f'page-{i:03d}.png') for i in range(1,19)],6)
school=ROOT/'examples/collection_audit/generated-limits/school-long'
board('school-long','별도 작성용 가정통신문 장문 시험 — 원본 PDF 재사용 시험과 구분',
      [(f'{label} {i}쪽',school/backend/f'page-{i:03d}.png') for backend,label in [('hancom','한글'),('word','Word')] for i in range(1,6)],5)
plan=ROOT/'examples/collection_audit/run1/06-government-plan'
board('plan-orphan','빈 장식 문단을 입력칸으로 오인한 경우 — 원본 3쪽이 4쪽으로 증가',[
    ('원본 신청서 3쪽',plan/'baseline/page-003.png'),
    ('입력 후 3쪽',plan/'single-slot/preview/page-003.png'),
    ('입력 후 4쪽',plan/'single-slot/preview/page-004.png')],3)
print(OUT)
