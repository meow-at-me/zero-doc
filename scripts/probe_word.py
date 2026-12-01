import win32com.client, pathlib, shutil, tempfile
p=pathlib.Path(tempfile.mkdtemp(prefix='zero_doc_render_'))
examples = pathlib.Path(__file__).resolve().parents[1]/'examples/school_event'
shutil.copy2(examples/'formatted.docx',p/'input.docx')
w=win32com.client.DispatchEx('Word.Application')
w.Visible=False; w.DisplayAlerts=0; w.AutomationSecurity=3
print('created',w.Version,flush=True)
try:
 d=w.Documents.Open(str(p/'input.docx'),ConfirmConversions=False,ReadOnly=True,AddToRecentFiles=False,Visible=False,OpenAndRepair=False,NoEncodingDialog=True)
 print('opened',flush=True)
 d.ExportAsFixedFormat(str(p/'output.pdf'),17)
 print('exported',str(p),flush=True)
 shutil.copy2(p/'output.pdf',examples/'formatted.pdf')
 d.Close(False)
finally: w.Quit()
