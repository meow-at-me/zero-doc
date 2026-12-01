import json,pathlib,shutil,tempfile
import win32com.client
import fitz
root=pathlib.Path(__file__).resolve().parents[1]
d=root/'examples'/'real_school_form'
files={'reference':root/'references'/'downloads'/'syu_club_plan.docx','original':d/'original.docx','formatted':d/'formatted.docx'}
p=pathlib.Path(tempfile.mkdtemp(prefix='zero_doc_qa_'))
w=win32com.client.DispatchEx('Word.Application'); w.Visible=False; w.DisplayAlerts=0; w.AutomationSecurity=3
report={'renderer':'Microsoft Word','version':w.Version,'files':{}}
try:
 for name,source in files.items():
  shutil.copy2(source,p/(name+'.docx'))
  doc=w.Documents.Open(str(p/(name+'.docx')),ConfirmConversions=False,ReadOnly=True,AddToRecentFiles=False,Visible=False,OpenAndRepair=False,NoEncodingDialog=True)
  try:
   doc.Repaginate(); doc.ExportAsFixedFormat(str(p/(name+'.pdf')),17)
  finally: doc.Close(False)
  shutil.copy2(p/(name+'.pdf'),d/(name+'.pdf'))
  pdf=fitz.open(d/(name+'.pdf'))
  for i,page in enumerate(pdf): page.get_pixmap(matrix=fitz.Matrix(1.3,1.3)).save(d/f'{name}-{i+1}.png')
  report['files'][name]={'pages':len(pdf),'text_characters':sum(len(page.get_text()) for page in pdf)}
  print(name,len(pdf),flush=True)
finally: w.Quit()
(d/'render_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
