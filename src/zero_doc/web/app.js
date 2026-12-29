'use strict';
const $ = id => document.getElementById(id);
const token = location.hash.slice(1).replace(/^token=/, '') || sessionStorage.getItem('zero-doc-session') || '';
if(token) sessionStorage.setItem('zero-doc-session', token);
history.replaceState(null, '', location.pathname);
let docs, plan, chosen = {}, busy = false, previewURL;
const status = (message, error=false) => { $('status').textContent=message; $('status').classList.toggle('error',error); };
async function api(path, body) {
  const response = await fetch(path,{method:body===undefined?'GET':'POST',headers:{'X-Zero-Doc-Token':token,...(body===undefined?{}:{'Content-Type':'application/json'})},...(body===undefined?{}:{body:JSON.stringify(body)})});
  if(!response.ok){let info;try{info=await response.json();}catch{info={message:'처리하지 못했습니다. 다시 시도해 주세요.'};}throw new Error(info.message || info.error?.message || JSON.stringify(info));}
  return response;
}
function setBusy(value){busy=value;document.querySelectorAll('button,input,select,textarea').forEach(el=>el.disabled=value);$('cancel-job').hidden=!value;$('cancel-job').disabled=false;if(!value&&$('template-mode').value==='default')$('source-mode').disabled=true;}
async function fileData(input){const file=input.files[0];if(!file)throw new Error('원문과 기준 서식을 모두 선택하세요.');if(file.size>12*1024*1024)throw new Error('파일 크기가 12MB를 넘습니다. 용량을 줄인 뒤 다시 선택하세요.');return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});reader.onerror=()=>reject(new Error('파일을 읽지 못했습니다.'));reader.readAsDataURL(file);});}
function renderNodes(kind){const box=$(kind+'-nodes');box.replaceChildren();const query=$(kind+'-search').value.toLocaleLowerCase();for(const node of docs[kind].nodes){if(!node.text.toLocaleLowerCase().includes(query)&&!node.id.includes(query))continue;const button=document.createElement('button');button.className='node';button.classList.toggle('selected',chosen[kind]===node.id);button.classList.toggle('protected',kind==='template'&&plan.protected_node_ids.includes(node.id));button.setAttribute('aria-pressed',String(chosen[kind]===node.id));const label=document.createElement('small');label.textContent=node.id+(kind==='template'&&plan.protected_node_ids.includes(node.id)?' · 보호됨':'');button.append(label,document.createTextNode(node.text||'(빈 문단)'));button.onclick=()=>{chosen[kind]=node.id;renderNodes(kind);};box.append(button);}}
function redraw(){renderNodes('source');renderNodes('template');const connected=new Set(plan.slots.flatMap(s=>s.source_node_ids));const nonempty=docs.source.nodes.filter(n=>n.text.trim());$('coverage').textContent=`원문 ${nonempty.filter(n=>connected.has(n.id)).length} / ${nonempty.length}개 연결`;const list=$('mappings');list.replaceChildren();for(const slot of plan.slots){const row=document.createElement('div');const text=document.createElement('span');text.textContent=`${slot.source_node_ids.join(', ')} → ${slot.target_id} · ${docs.source.nodes.find(n=>n.id===slot.source_node_ids[0])?.text.slice(0,80)||''}`;const remove=document.createElement('button');remove.textContent='연결 해제';remove.onclick=()=>{plan.slots=plan.slots.filter(s=>s!==slot);redraw();};row.append(text,remove);list.append(row);}}
$('inspect').onclick=async()=>{try{setBusy(true);status('문서 구조를 읽고 있습니다.');const source=$('source-mode').value==='text'?{text:$('source-text').value}:await fileData($('source')),template=await fileData($('template'));docs=await(await api('/api/inspect',{source,template})).json();plan={schema_version:'1',source_sha256:docs.source.source_sha256,template_sha256:docs.template.source_sha256,grow_mapped_rows:docs.template.format==='docx',slots:[],protected_node_ids:[]};chosen={};$('workspace').hidden=false;$('result').hidden=true;redraw();status('문단 연결 대기');}catch(e){status(e.message,true);}finally{setBusy(false);}};
for(const kind of ['source','template']){$(kind+'-search').oninput=()=>renderNodes(kind);$(kind).onchange=()=>{docs=null;plan=null;$('workspace').hidden=true;$('result').hidden=true;status('파일이 바뀌었습니다. 문단 불러오기를 다시 눌러 주세요.');};}
$('connect').onclick=()=>{if(!chosen.source||!chosen.template)return status('양쪽에서 문단을 하나씩 선택하세요.',true);if(plan.protected_node_ids.includes(chosen.template))return status('보호한 문단입니다. 다른 위치를 선택하거나 보호를 해제하세요.',true);if(plan.slots.some(s=>s.source_node_ids.includes(chosen.source)))return status('이미 연결된 문단입니다. 기존 연결을 해제한 후 다시 연결하세요.',true);const target=docs.template.nodes.find(n=>n.id===chosen.template);const existing=plan.slots.find(s=>s.target_id===target.id);if(existing)existing.source_node_ids.push(chosen.source);else plan.slots.push({target_id:target.id,expected_text:target.text,source_node_ids:[chosen.source]});redraw();status('연결 완료');};
$('protect').onclick=()=>{const id=chosen.template;if(!id)return status('보호할 서식 문단을 선택하세요.',true);if(plan.slots.some(s=>s.target_id===id))return status('연결을 먼저 해제한 뒤 보호하세요.',true);plan.protected_node_ids=plan.protected_node_ids.includes(id)?plan.protected_node_ids.filter(n=>n!==id):[...plan.protected_node_ids,id];redraw();};
$('plan').onchange=async()=>{try{const candidate=JSON.parse(await $('plan').files[0].text());if(candidate.source_sha256!==plan.source_sha256||candidate.template_sha256!==plan.template_sha256)throw new Error('현재 원문·서식과 다른 작업 계획입니다.');if(!Array.isArray(candidate.slots))throw new Error('작업 계획의 연결 목록이 올바르지 않습니다.');plan={...candidate,protected_node_ids:candidate.protected_node_ids||[]};redraw();status('작업 계획을 불러왔습니다.');}catch(e){status(e.message,true);}};
async function download(name,preview=false){const response=await api('/api/download?name='+encodeURIComponent(name));const url=URL.createObjectURL(await response.blob());if(preview){if(previewURL)URL.revokeObjectURL(previewURL);previewURL=url;const page=document.createElement('img');page.src=url;page.alt='생성된 문서 첫 페이지';$('preview').replaceChildren(page);$('preview').hidden=false;}else{const link=document.createElement('a');link.href=url;link.download=name.split('/').pop();link.click();setTimeout(()=>URL.revokeObjectURL(url),10000);}}
async function poll(){try{const job=await(await api('/api/status')).json();if(job.state==='running'){const step=job.stages?.find(s=>s.status==='running');if(step)status(step.name+' 중');setTimeout(poll,800);return;}setBusy(false);if(job.error?.code==='authoring_failed') refreshAccount();if(job.state!=='complete')throw new Error(job.error?.message||job.error||'문서를 생성하지 못했습니다.');$('result').hidden=false;renderDraft(job.report);buildEditor(job.report);refreshHistory();$('report').textContent=JSON.stringify(job.report,null,2);$('result-summary').textContent=`미입력 항목 ${(job.report.needs_input||[]).length}개 · PDF: ${({'not_checked':'미생성','failed':'실패','success':'완료','pass':'완료','needs_review':'출력 완료 · 검토 필요'}[job.report.rendering?.status]||job.report.rendering?.status||'미검사')}`;$('downloads').replaceChildren();$('preview').hidden=true;for(const name of job.artifacts||[]){if(!/\.(hwpx?|docx|pdf)$/i.test(name))continue;const button=document.createElement('button');button.className='secondary';button.textContent=name===job.report.result?'검토용 문서 내려받기':name.startsWith('result.')?name+' 내려받기':name.endsWith('.pdf')?'PDF 내려받기':name;button.onclick=()=>download(name).catch(e=>status(e.message,true));$('downloads').append(button);}await configurePreviews(job.artifacts||[]);status(job.report.layout_review?.status==='failed'?'출력물에서 입력 내용이 누락됐습니다. 해당 표 행의 높이와 입력 위치를 확인하세요.':job.report.status==='failed'?'양식 준수 검사 실패 · 결과 보고서를 확인하세요.':job.report.layout_review?.status==='warning'?'쪽 나눔 또는 테두리 겹침 검토 필요 · 검사 결과에서 페이지를 확인하세요.':job.report.rendering?.status==='failed'?'문서는 저장됐지만 페이지 출력에 실패했습니다. 수정본 출력으로 다시 시도하세요.':job.report.output_review?.status==='warning'?'인쇄 결과에 확인할 항목이 있습니다. 초안 위의 안내를 확인하세요.':'문서 생성됨 · 확인 항목과 출력 페이지를 검토하세요.',job.report.status==='failed'||job.report.rendering?.status==='failed'||job.report.output_review?.status==='warning');$('result').scrollIntoView({behavior:'smooth'});}catch(e){setBusy(false);status(e.message,true);}}
$('run').onclick=async()=>{try{if(!plan.slots.length)throw new Error('먼저 내용을 넣을 위치를 연결하세요.');setBusy(true);$('result').hidden=true;status('문서 생성 중');const file=$('proposal-contract').files[0];const contract=file?JSON.parse(await file.text()):undefined;if(file&&(!contract||typeof contract!=='object'||Array.isArray(contract)))throw new Error('양식 규칙 JSON을 확인하세요.');await api('/api/run',{plan:contract?{...plan,grow_mapped_rows:!!contract.grow_mapped_rows,compact_body_spacing:!!contract.compact_body_spacing}:plan,contract,backend:$('backend').value||null});poll();}catch(e){setBusy(false);status(e.message,true);}};
if(!token){status('접근 세션이 없습니다. zero-doc 창에서 브라우저를 다시 열어 주세요.',true);setBusy(true);}
const refreshAccount = connectAccount(api, Boolean(token));

const helpToggle=$("help-toggle");function closeHelp(){ $("help-panel").hidden=true;helpToggle.setAttribute("aria-expanded","false"); }
helpToggle.onclick=()=>{const open=$("help-panel").hidden;$("help-panel").hidden=!open;helpToggle.setAttribute("aria-expanded",String(open));};
document.addEventListener("keydown",e=>{if(e.key==="Escape"){closeHelp();helpToggle.focus();}});
document.addEventListener("click",e=>{if(!$("help-panel").contains(e.target)&&!helpToggle.contains(e.target))closeHelp();});

function invalidateSource(){sessionStorage.setItem('zero-doc-memo',$('source-text').value);docs=null;plan=null;$("workspace").hidden=true;$("result").hidden=true;status("원문 변경 · 문단 불러오기 필요");}
$("source-mode").onchange=()=>{$("source-file-label").hidden=$("source-mode").value!=="file";$("source-text-label").hidden=$("source-mode").value!=="text";invalidateSource();};
$("source-text").oninput=invalidateSource;

function updateFormMode(){const quick=$('template-mode').value==='default';$('authoring-notice').hidden=!quick;$('quick-backend').closest('.output-options').hidden=!quick;$('custom-template').hidden=quick;$('ai-submit').hidden=!quick;$('inspect').hidden=quick;$('figure-image').closest('label').hidden=!quick;if(quick&&$('source-mode').value==='file'){$('source-mode').value='text';$('source-mode').onchange();}$('source-mode').disabled=quick;}
$('template-mode').onchange=()=>{invalidateSource();updateFormMode();};
$('quick-create').onclick=async()=>{try{if($('source-mode').value!=='text')throw new Error('기본 서식은 직접 입력을 선택하세요.');if(!$('source-text').value.trim())throw new Error('제목과 본문을 입력하세요.');setBusy(true);$('result').hidden=true;status('문장 작성·문서 출력 중');await api('/api/run',{default_template:true,image:$('figure-image').files.length?await fileData($('figure-image')):null,text:$('source-text').value,backend:$('quick-backend').value||null,profile:$('writing-profile').value,form:$('default-form').value,output_format:$('output-format').value});poll();}catch(e){setBusy(false);status(e.message,true);}};
updateFormMode();

function updatePreviewBackend() {
  const hwp = $('output-format').value === 'hwp';
  const preview = $('quick-pdf');
  preview.value = hwp ? 'hancom' : 'word';
  preview.textContent = hwp ? 'PDF 생성 (한글 필요)' : 'PDF 생성 (Word 필요)';
}
$('output-format').onchange = updatePreviewBackend;

function renderDraft(report){const box=$('draft-preview');box.replaceChildren();if(!report.draft)return;renderFormNotes(report,box);if(report.content_review?.warnings?.length){const warning=document.createElement('p');warning.textContent='\uC6D0\uBB38 \uB300\uC870 \uACBD\uACE0 '+report.content_review.warnings.length+'\uAC1C: \uC218\uCE58\u00B7\uC870\uAC74\u00B7\uB204\uB77D\uC744 \uC6D0\uBB38\uACFC \uBE44\uAD50\uD558\uC138\uC694. \uC790\uC138\uD55C \uD56D\uBAA9\uC740 \uAC80\uC0AC \uBCF4\uACE0\uC11C\uC5D0\uC11C \uD655\uC778\uD560 \uC218 \uC788\uC2B5\uB2C8\uB2E4.';box.append(warning);}const title=document.createElement('h3');title.textContent=report.draft.title;box.append(title);renderDraftBlocks(box,report.draft.blocks);if(report.needs_input?.length){const label=document.createElement('h4');label.textContent='확인할 정보';box.append(label);const list=document.createElement('ul');for(const value of report.needs_input){const li=document.createElement('li');li.textContent=value;list.append(li);}box.append(list);}}


let previewPages=[], previewIndex=0;
async function showPreview(index){
  if(index<0||index>=previewPages.length)return;
  await download(previewPages[index],true);previewIndex=index;
  $('preview-page').textContent=`${index+1} / ${previewPages.length} 쪽`;
  $('preview-prev').disabled=index===0;
  $('preview-next').disabled=index===previewPages.length-1;
}
async function configurePreviews(artifacts){
  previewPages=artifacts.filter(n=>/(^|\/)page-\d+\.png$/.test(n)).sort();
  const primary=previewPages.filter(n=>n.startsWith('preview/'));
  if(primary.length)previewPages=primary;
  $('preview-controls').hidden=!previewPages.length;
  if(previewPages.length)await showPreview(0);
}
$('preview-prev').onclick=()=>showPreview(previewIndex-1).catch(e=>status(e.message,true));
$('preview-next').onclick=()=>showPreview(previewIndex+1).catch(e=>status(e.message,true));
function renderFormNotes(report,box){
  if(!report.form)return;
  const label=document.createElement('p');label.textContent='적용 서식: '+report.form.name;box.append(label);
  for(const note of report.form.notes||[]){const item=document.createElement('p');item.textContent=note;box.append(item);}
  if(report.form.source_url){const link=document.createElement('a');link.href=report.form.source_url;link.textContent='기본 서식 출처';link.target='_blank';link.rel='noopener';box.append(link);}
}

function renderDraftBlocks(box,blocks){
  let list=null;
  for(const block of blocks){
    if(block.kind==='bullet'){
      if(!list){list=document.createElement('ul');box.append(list);}
      const item=document.createElement('li');item.textContent=block.text;list.append(item);continue;
    }
    list=null;
    if(block.kind==='table'&&block.table){
      const table=document.createElement('table');table.className='draft-table';
      const caption=document.createElement('caption');caption.textContent=block.text;table.append(caption);
      const head=document.createElement('thead'),tr=document.createElement('tr');
      for(const value of block.table.headers){const th=document.createElement('th');th.scope='col';th.textContent=value;tr.append(th);}
      head.append(tr);table.append(head);const body=document.createElement('tbody');
      for(const row of block.table.rows){const tr=document.createElement('tr');for(const value of row.cells){const td=document.createElement('td');td.textContent=value;tr.append(td);}body.append(tr);}
      table.append(body);box.append(table);continue;
    }
    const item=document.createElement(block.kind==='heading'?'h4':'p');item.textContent=block.text;box.append(item);
  }
}

let editableDraft=null;
function buildEditor(report){if(report.form?.id)$('default-form').value=report.form.id;
  editableDraft=report.draft?structuredClone(report.draft):null;
  $('edit-panel').hidden=!editableDraft;
  const box=$('draft-editor');box.replaceChildren();if(!editableDraft)return;
  $('output-format').value = report.result?.endsWith('.hwp') ? 'hwp' : 'docx';
  updatePreviewBackend();
  $('quick-backend').value = report.rendering?.status && report.rendering.status !== 'not_checked' ? $('quick-pdf').value : '';
  function field(label,value,save){const l=document.createElement('label');l.textContent=label;const input=document.createElement('textarea');input.rows=2;input.value=value;input.oninput=()=>save(input.value);l.append(input);box.append(l);}
  field('문서 제목',editableDraft.title,v=>editableDraft.title=v);
  editableDraft.blocks.forEach((block,i)=>{
    field(`${i+1}. ${block.kind==='table'?'표 제목':block.kind==='bullet'?'목록':'본문'}`,block.text,v=>block.text=v);
    if(block.table){block.table.headers.forEach((v,c)=>field(`열 ${c+1} 제목`,v,x=>block.table.headers[c]=x));block.table.rows.forEach((row,r)=>row.cells.forEach((v,c)=>field(`${r+1}행 ${c+1}열`,v,x=>row.cells[c]=x)));}
  });
  const review=report.output_review;
  if(review?.status==='warning'){
    const details=[];
    const tables=editableDraft.blocks.filter(block=>block.table);
    (review.table_columns||[]).forEach((check,i)=>{
      if(check.status!=='pass'){
        const where=check.first_page ? ` (${check.first_page}쪽)` : '';
        details.push(`‘${tables[i]?.text||'표'}’의 각 값이 원문과 같은 행·열에 있는지 확인하세요.${where}`);
      }
    });
    if(review.missing_text?.length) details.push('출력에서 찾지 못한 내용: '+review.missing_text.join(' / '));
    if(review.empty_pages?.length) details.push('빈 페이지: '+review.empty_pages.join(', '));
    if(review.out_of_page_text?.length) details.push('페이지 밖 글자: '+review.out_of_page_text.join(', '));
    if(review.page_geometry==='warning') details.push('인쇄 미리보기에서 글자가 쪽 경계나 표 테두리와 겹치는지 확인하세요.');
    const alert=document.createElement('p');alert.className='error';alert.textContent=details.join(' ');
    $('draft-preview').prepend(alert);
  }
}
$('recompile').onclick=async()=>{try{setBusy(true);status('수정본 검사·출력 중');await api('/api/recompile',{edited_draft:editableDraft,form:$('default-form').value,output_format:$('output-format').value,backend:$('quick-backend').value||null});poll();}catch(e){setBusy(false);status(e.message,true);}};
async function refreshHistory(){const data=await(await api('/api/history')).json();const select=$('job-history');$('history-controls').hidden=!data.jobs.length;select.replaceChildren();for(const job of data.jobs){const option=document.createElement('option');option.value=job.id;option.textContent=job.title+' · '+job.id;select.append(option);}}
$('restore-job').onclick=async()=>{try{await api('/api/restore',{job_id:$('job-history').value});await poll();const response=await api('/api/download?name=source.txt');$('source-text').value=await response.text();}catch(e){status(e.message,true);}};
async function restoreSession(){if(!token)return;try{$('source-text').value=sessionStorage.getItem('zero-doc-memo')||'';await refreshHistory();const state=await(await api('/api/status')).json();if(state.state==='running'){setBusy(true);poll();}else if(state.state==='complete'){await poll();if(!$('source-text').value&&state.artifacts?.includes('source.txt')){$('source-text').value=await(await api('/api/download?name=source.txt')).text();}}}catch(e){status(e.message,true);}}
restoreSession();

$('example-docx').onclick = async () => {
  const info = $('example-info');
  $('example-docx').disabled = true;
  info.textContent = '예제 문서를 만들고 있습니다.';
  try {
    const response = await api('/api/example', {});
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement('a');
    link.href = url;
    link.download = 'zero-doc-example.docx';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    info.textContent = '예제를 만들었습니다. 브라우저 다운로드 목록에서 zero-doc-example.docx를 확인하세요.';
  } catch (e) {
    info.textContent = '예제를 만들지 못했습니다. ' + e.message;
  } finally {
    $('example-docx').disabled = busy;
  }
};

async function checkSetup() {
  const list = $('setup-list');
  const note = $('setup-note');
  $('refresh-setup').disabled = true;
  note.textContent = '설치 상태를 확인하고 있습니다.';
  list.replaceChildren();
  try {
    const setup = await (await api('/api/setup')).json();
    const add = (feature, result) => {
      const label = document.createElement('dt');
      const detail = document.createElement('dd');
      label.textContent = feature;
      detail.textContent = result;
      list.append(label, detail);
    };
    add('DOCX 서식 채우기', '이 PC에서 사용 가능');
    add('메모 자동 작성', setup.codex ? 'AI 연결 프로그램 있음' : '최신 zero-doc 설치판이나 무설치판 필요');
    for (const [title, key, app] of [
      ['HWP 저장', 'hwp', '한글'], ['HWP 미리보기', 'hancom_pdf', '한글'],
      ['DOCX 미리보기', 'word_pdf', 'Word']
    ]) {
      const messages = {
        detected: app + ' 감지',
        application_not_detected: app + ' 설치를 확인하세요.',
        missing_dependencies: '추가 패키지 필요 · 설치판을 다시 설치하거나 README의 설치 방법을 확인하세요.',
        requires_windows: 'Windows와 ' + app + ' 필요'
      };
      add(title, messages[setup[key]] || '확인하지 못했습니다.');
    }
    note.textContent = '이 PC에서 찾은 프로그램입니다. 실제 문서 출력은 검사하지 않습니다.';
  } catch (e) {
    note.textContent = '설치 상태를 확인하지 못했습니다. zero-doc에서 브라우저를 다시 열어 주세요.';
  } finally {
    $('refresh-setup').disabled = busy;
  }
}
$('refresh-setup').onclick = () => { checkSetup(); refreshAccount(); };
if (token) checkSetup();

$('cancel-job').onclick=async()=>{await api('/api/cancel',{});status('취소 요청됨 · 현재 단계가 끝나면 중단합니다.');};
