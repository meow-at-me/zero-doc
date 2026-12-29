'use strict';
const el=id=>document.getElementById(id);
const token=sessionStorage.getItem('zero-doc-session')||'';
let caseId,selection,result,preparedURL,nodes=[];
function fieldOptions(){
  const query=el('field-search').value.trim().toLowerCase();
  const options=[];
  for(const n of nodes){
    const a=n.area||{};
    const location=a.kind==='cell'?'표 '+a.table+' · '+a.row+'행 '+a.column+'열':'본문';
    const caption=n.id+' · '+location+' · '+(n.text.trim()||'빈칸')+'　'+(a.label||'');
    if(caption.toLowerCase().includes(query))options.push(new Option(caption.slice(0,140),n.id));
  }
  el('field-node').replaceChildren(...options);
}
function setContract(c){
  el('contract').value=JSON.stringify(c,null,2);
  el('field-list').replaceChildren(...c.fields.map(f=>{
    const li=document.createElement('li');li.textContent=f.node_id+' '+(f.expected_text||'빈칸')+' ';
    const remove=document.createElement('button');remove.textContent='제거';remove.onclick=()=>{
      const current=JSON.parse(el('contract').value);current.fields=current.fields.filter(x=>x.node_id!==f.node_id);current.reviewed=false;setContract(current);};
    li.append(remove);return li;
  }));
}
el('field-search').oninput=fieldOptions;
action('add-field',async()=>{const c=JSON.parse(el('contract').value),n=nodes.find(n=>n.id===el('field-node').value);
  if(!n||c.fields.some(f=>f.node_id===n.id))throw Error('추가할 문단을 선택하세요.');
  const limit=el('max-chars').valueAsNumber;
  if(el('max-chars').value&&(!Number.isInteger(limit)||limit<1))throw Error('글자 수는 양의 정수로 입력하세요.');
  c.fields.push({node_id:n.id,expected_text:n.text,area:n.area.kind,required:true,max_chars:Number.isNaN(limit)?null:limit});
  c.reviewed=false;setContract(c);el('message').textContent='입력칸을 추가했습니다.';});
action('review',async()=>{const c=JSON.parse(el('contract').value);if(!c.fields.length)throw Error('작성할 입력칸을 선택하세요.');c.reviewed=true;setContract(c);el('message').textContent='양식 규칙을 검토했습니다.';});
el('contract-file').onchange=async()=>{try{const c=JSON.parse(await el('contract-file').files[0].text());setContract(c);}catch{el('message').textContent='규칙 파일 형식을 확인하세요.';}};
async function request(path,body){
  const r=await fetch(path,{method:body?'POST':'GET',headers:{'X-Zero-Doc-Token':token,...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined});
  if(!r.ok){const err=await r.json();throw Error(err.error?.message||'요청에 실패했습니다.');}
  return r;
}
connectAccount(request, Boolean(token));
const post=async(action,body)=>(await request('/api/iris/'+action,body)).json();
function action(id,run){el(id).onclick=async()=>{const buttons=document.querySelectorAll('button');buttons.forEach(b=>b.disabled=true);el('message').textContent='처리 중';try{await run();}catch(e){el('message').textContent=e.message;}finally{buttons.forEach(b=>b.disabled=false);}};}
action('search',async()=>{const r=await post('search',{query:el('query').value});el('matches').replaceChildren(...r.results.map(d=>new Option(d.title,d.url)));el('url').value=el('matches').value;el('message').textContent=r.results.length+'건';});
el('matches').onchange=()=>el('url').value=el('matches').value;
action('collect',async()=>{el('draft').hidden=el('forms').hidden=el('output').hidden=true;const r=await post('collect',{url:el('url').value});caseId=r.case;
  const forms=r.files.filter(d=>/\.(hwp|hwpx|docx)$/i.test(d.file)).sort((a,b)=>Number(b.role_candidate==='upload_template')-Number(a.role_candidate==='upload_template'));
  el('files').replaceChildren(...forms.map(d=>new Option(d.file,d.file)));el('forms').hidden=!forms.length;el('message').textContent='첨부 목록을 읽었습니다.';});
el('files').onchange=()=>{el('draft').hidden=el('output').hidden=true;};
action('prepare',async()=>{el('draft').hidden=true;const r=await post('prepare',{case:caseId,file:el('files').value});selection=r.selection;
  if(preparedURL)URL.revokeObjectURL(preparedURL);preparedURL=URL.createObjectURL(new Blob([JSON.stringify(r.preparation,null,2)],{type:'application/json'}));el('prepared').href=preparedURL;
  nodes=r.preparation.template_nodes;fieldOptions();setContract(r.preparation.contract);el('draft').hidden=false;el('message').textContent='작성할 입력칸을 선택하세요.';});
action('write',async()=>{el('output').hidden=true;await post('write',{case:caseId,selection,contract:JSON.parse(el('contract').value),facts:el('facts').value});
  for(;;){await new Promise(r=>setTimeout(r,1000));const job=await(await request('/api/status')).json();if(job.state==='running')continue;
    if(job.state==='needs_input'){el('message').textContent=[...job.report.questions,...job.report.missing_fields].join(' · ');break;}
    if(job.state!=='complete')throw Error(job.error?.message||'작성을 완료하지 못했습니다.');result=job.report.result;
    el('output').hidden=false;el('pdf').hidden=!job.artifacts.includes('preview/document.pdf');el('message').textContent=job.report.status==='failed'?'출력물 또는 준수 검사 실패':job.report.layout_review?.status==='warning'?'양식과 다른 쪽 나눔 또는 테두리 겹침이 있습니다. PDF를 확인하세요.':'출력물 검토 필요';break;}});
async function artifact(name){const r=await request('/api/download?name='+encodeURIComponent(name));return URL.createObjectURL(await r.blob());}
action('pdf',async()=>{const url=await artifact('preview/document.pdf');location.assign(url);});
action('doc',async()=>{const a=document.createElement('a');a.href=await artifact(result);a.download=result;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);});
