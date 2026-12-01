"""Package existing real output PDFs and page images into an offline HTML viewer."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ('공문', '주민 디지털 교육 강사 추천 협조 요청', '수신·제목·협조 요청·발신 명의가 있는 대외 공문', 'acceptance-official-r2/official_letter'),
    ('가정통신문', '3학년 현장체험학습 안내', '행사 일정표·준비물·유의사항·보호자 회신란', 'acceptance-structured-r1/parent_notice'),
    ('내부 보고서', '주민 디지털 교육 시범 운영 계획', '결재란·추진 조건·운영 일정·교육 내용·예산', 'acceptance-r2/short_report'),
    ('사업 제안서', '공공시설 에너지 모니터링 시범사업', '결재란·사업 목표·추진 방법·일정·사업비', 'acceptance-r2/grant_proposal'),
]

documents = []
for category, title, description, folder in CASES:
    preview = ROOT / 'examples/public_form' / folder / 'preview'
    pages = sorted(preview.glob('page-*.png'))
    if not pages:
        raise RuntimeError(f'No output page images: {preview}')
    documents.append(dict(category=category, title=title, description=description,
                          pages=['data:image/png;base64,' + base64.b64encode(p.read_bytes()).decode() for p in pages],
                          pdf=base64.b64encode((preview / 'document.pdf').read_bytes()).decode()))

HTML = r'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>zero-doc 실제 문서 출력물</title><style>
:root{font-family:"Malgun Gothic",system-ui,sans-serif;color:#203246;background:#edf1f5;font-size:14px}*{box-sizing:border-box}body{margin:0}button,a{font:inherit}button{cursor:pointer}button:disabled{cursor:default;opacity:.35}button:focus-visible,a:focus-visible{outline:3px solid #eea72f;outline-offset:3px}
header{height:76px;background:#142d45;color:white;display:flex;align-items:center;justify-content:space-between;padding:0 30px;gap:20px}header strong{font-size:25px;letter-spacing:-1px}header span{font-size:13px;color:#c4d2e0}header .heading{display:flex;align-items:center;gap:22px}.shell{display:grid;grid-template-columns:286px minmax(0,1fr);min-height:calc(100vh - 76px)}aside{background:white;border-right:1px solid #d6dfe7;padding:26px 18px}aside h1{font-size:18px;margin:0 10px 8px}.intro{color:#637489;font-size:12px;line-height:1.8;margin:0 10px 22px}.doc{width:100%;background:white;border:1px solid #dce3eb;border-radius:10px;padding:17px 15px;margin-bottom:12px;text-align:left;color:#24384d;transition:.15s}.doc:hover{border-color:#829fbd;background:#f8fafc}.doc[aria-pressed=true]{border-color:#235d94;background:#edf4fc;box-shadow:inset 3px 0 #235d94}.doc .type{display:block;color:#35638e;font-size:11px;font-weight:700;margin-bottom:7px}.doc strong{display:block;font-size:14px;line-height:1.6}.doc small{display:block;margin-top:10px;color:#788697;font-size:11px}.notice{margin:26px 10px 0;border-top:1px solid #e2e7ed;padding-top:18px;color:#6e7c8b;font-size:12px;line-height:1.9}main{min-width:0}.titlebar{background:#fff;padding:23px 30px 20px;border-bottom:1px solid #d6dfe7}.eyebrow{font-size:11px;font-weight:700;color:#3a6d9c;margin-bottom:7px}.titlebar h2{margin:0 0 8px;font-size:22px;letter-spacing:-.7px}.titlebar p{margin:0;font-size:12px;color:#748395}.toolbar{position:sticky;top:0;z-index:2;background:#f8fafcee;backdrop-filter:blur(8px);border-bottom:1px solid #d6dfe7;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 24px;flex-wrap:wrap}.controls{display:flex;align-items:center;gap:8px}.toolbar button,.toolbar a{border:1px solid #cbd6e1;border-radius:6px;background:white;color:#29425b;text-decoration:none;padding:8px 12px;line-height:1.2}.toolbar a.primary{background:#245e95;color:white;border-color:#245e95}.counter{font-size:12px;min-width:68px;text-align:center;font-variant-numeric:tabular-nums}.canvas{padding:30px 24px 50px;overflow:auto;text-align:center;min-height:70vh}.paper{display:block;width:100%;max-width:820px;height:auto;margin:0 auto;background:white;box-shadow:0 4px 22px #18334c24}.caption{margin-top:18px;font-size:12px;color:#718194}.error{color:#a32626}.footer{font-size:11px;color:#8a97a5;margin-top:12px}@media(max-width:800px){header{padding:0 18px;height:65px}header span{font-size:11px}.shell{display:block}aside{padding:18px;border-right:0;border-bottom:1px solid #d6dfe7}aside h1{font-size:16px}.intro,.notice{display:none}nav{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin-top:14px}.doc{margin:0;padding:12px}.doc strong{font-size:12px}.doc small{margin-top:6px}.titlebar{padding:20px}.titlebar h2{font-size:19px}.toolbar{padding:10px 14px}.toolbar button,.toolbar a{padding:8px}.canvas{padding:20px 12px}.heading span{display:none}}
</style></head><body>
<header><div class="heading"><strong>zero-doc</strong><span>실제 문서 출력물 미리보기</span></div><span>4개 문서 · 오프라인 뷰어</span></header>
<div class="shell"><aside><h1>업무 문서 예제</h1><p class="intro">문서를 선택하면 실제 출력된 페이지가<br>오른쪽에 표시됩니다.</p><nav id="documents" aria-label="문서 선택"></nav><p class="notice">가상 기관과 가상 업무 내용으로 만든 예제입니다.<br><br>한글에서 출력한 PDF와 페이지 이미지를 그대로 담았습니다. 결재·등록번호·서명 등은 실제 업무에서 확인 후 입력해야 합니다.</p></aside>
<main><section class="titlebar"><div class="eyebrow" id="category"></div><h2 id="title"></h2><p id="description"></p></section>
<div class="toolbar"><div class="controls"><button id="previous" aria-label="이전 쪽">←</button><span id="page-counter" class="counter" aria-live="polite"></span><button id="next" aria-label="다음 쪽">→</button></div><div class="controls"><button id="zoom-out" aria-label="축소">−</button><button id="fit" title="화면 너비에 맞추기">너비 맞춤</button><button id="zoom-in" aria-label="확대">＋</button></div><div class="controls"><a id="open-pdf" target="_blank" rel="noopener">PDF 열기 ↗</a><a id="download-pdf" class="primary">PDF 내려받기</a></div></div>
<div class="canvas" id="canvas"><img id="page" class="paper" alt=""><div class="caption" id="caption"></div><div class="footer">← → 키로 페이지를 넘길 수 있습니다.</div></div></main></div>
<script id="document-data" type="application/json">__DOCUMENTS__</script>
<script>
'use strict';
const docs=JSON.parse(document.getElementById('document-data').textContent),$=id=>document.getElementById(id);
let selected=0,page=0,width=null;
const urls=docs.map(doc=>{const bytes=Uint8Array.from(atob(doc.pdf),c=>c.charCodeAt(0));return URL.createObjectURL(new Blob([bytes],{type:'application/pdf'}));});
docs.forEach((doc,i)=>{const button=document.createElement('button');button.className='doc';button.dataset.index=i;button.setAttribute('aria-pressed','false');const type=document.createElement('span');type.className='type';type.textContent=String(i+1).padStart(2,'0')+' / '+doc.category;const title=document.createElement('strong');title.textContent=doc.title;const meta=document.createElement('small');meta.textContent='PDF · '+doc.pages.length+'쪽';button.append(type,title,meta);button.onclick=()=>select(i);$('documents').append(button);});
function display(){const doc=docs[selected];$('page').src=doc.pages[page];$('page').alt=doc.title+' '+(page+1)+'쪽';$('page-counter').textContent=(page+1)+' / '+doc.pages.length+' 쪽';$('previous').disabled=page===0;$('next').disabled=page===doc.pages.length-1;$('caption').textContent=doc.category+' · '+(page+1)+'쪽 / 전체 '+doc.pages.length+'쪽';$('page').style.width=width?width+'px':'100%';$('page').style.maxWidth=width?'none':'820px';$('zoom-out').disabled=width!==null&&width<=360;$('zoom-in').disabled=width!==null&&width>=1600;$('fit').textContent=width?Math.round(width/820*100)+'%':'너비 맞춤';}
function select(index){selected=index;page=0;width=null;const doc=docs[index];$('category').textContent=doc.category;$('title').textContent=doc.title;$('description').textContent=doc.description;$('open-pdf').href=urls[index];$('download-pdf').href=urls[index];$('download-pdf').download=doc.title+'.pdf';document.querySelectorAll('.doc').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));display();}
function turn(delta){const next=page+delta;if(next<0||next>=docs[selected].pages.length)return;page=next;display();}
$('previous').onclick=()=>turn(-1);$('next').onclick=()=>turn(1);$('fit').onclick=()=>{width=null;display();};$('zoom-in').onclick=()=>{width=Math.min(1600,(width||$('page').getBoundingClientRect().width)+120);display();};$('zoom-out').onclick=()=>{width=Math.max(360,(width||$('page').getBoundingClientRect().width)-120);display();};
document.addEventListener('keydown',event=>{if(event.altKey||event.ctrlKey||event.metaKey||event.shiftKey||/INPUT|TEXTAREA|SELECT/.test(event.target.tagName))return;if(event.key==='ArrowRight'){event.preventDefault();turn(1);}if(event.key==='ArrowLeft'){event.preventDefault();turn(-1);}});
$('page').onerror=()=>{$('caption').textContent='페이지 이미지를 불러오지 못했습니다. PDF 열기를 사용하세요.';$('caption').classList.add('error');};
select(0);
</script></body></html>'''

output = ROOT / 'output/sample-documents/index.html'
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(HTML.replace('__DOCUMENTS__', json.dumps(documents, ensure_ascii=False).replace('<', '\\u003c')), encoding='utf-8')
print(f'Created {output.name}: {len(documents)} documents, {sum(len(d["pages"]) for d in documents)} pages, {output.stat().st_size:,} bytes')
