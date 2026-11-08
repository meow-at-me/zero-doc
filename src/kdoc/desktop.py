"""Local desktop workflow. No server, upload, or model API."""
import json
import os
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .services import Package, sha
from .pipeline import run_pipeline


class App:
    def __init__(self, root):
        self.root = root
        root.title('한국어 업무 문서 정리')
        root.geometry('1050x760')
        self.events = queue.Queue()
        self.source = tk.StringVar(); self.template = tk.StringVar(); self.output = tk.StringVar()
        self.backend = tk.StringVar(value='미리보기 생략')
        self.status = tk.StringVar(value='원문과 기준 서식을 선택하세요. 원본은 덮어쓰지 않습니다.')
        self.plan = None; self.busy = False; self.result_dir = None
        frame = ttk.Frame(root,padding=18); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='문서를 기준 서식에 맞추기',font=('맑은 고딕',18,'bold')).pack(anchor='w')
        ttk.Label(frame,text='로컬 처리 · 자동 내용 생성 없음 · 결과는 제출 전에 검토하세요').pack(anchor='w',pady=(4,12))
        for label,var,kind in [('원문',self.source,'file'),('기준 서식',self.template,'file'),('새 결과 폴더',self.output,'directory')]:
            row=ttk.Frame(frame);row.pack(fill='x',pady=4)
            ttk.Label(row,text=label,width=15).pack(side='left')
            ttk.Entry(row,textvariable=var).pack(side='left',fill='x',expand=True)
            ttk.Button(row,text='선택',command=lambda v=var,k=kind:self.choose(v,k)).pack(side='left',padx=6)
        actions=ttk.Frame(frame);actions.pack(fill='x',pady=10)
        ttk.Button(actions,text='문단 불러오기',command=self.inspect).pack(side='left')
        ttk.Button(actions,text='기존 작업 계획 열기',command=self.load_plan).pack(side='left',padx=8)
        ttk.Combobox(actions,textvariable=self.backend,values=['미리보기 생략','한글 PDF','Word PDF'],state='readonly',width=18).pack(side='right')
        self.tabs=ttk.Notebook(frame);self.tabs.pack(fill='both',expand=True)
        mapping=ttk.Frame(self.tabs,padding=10);self.tabs.add(mapping,text='문단 연결')
        ttk.Label(mapping,text='왼쪽 원문과 오른쪽 서식 문단을 선택한 뒤 연결하세요. 복잡한 서식은 실행 전에 거절될 수 있습니다.').pack(anchor='w')
        lists=ttk.Frame(mapping);lists.pack(fill='both',expand=True,pady=8)
        self.left=tk.Listbox(lists,exportselection=False);self.left.pack(side='left',fill='both',expand=True)
        self.right=tk.Listbox(lists,exportselection=False);self.right.pack(side='left',fill='both',expand=True,padx=(10,0))
        ttk.Button(mapping,text='선택한 문단 연결',command=self.connect).pack(side='left')
        ttk.Button(mapping,text='선택한 서식 문단 보호',command=self.protect).pack(side='left',padx=8)
        ttk.Button(mapping,text='연결 모두 초기화',command=self.clear).pack(side='left')
        results=ttk.Frame(self.tabs,padding=10);self.tabs.add(results,text='검토 및 실행 결과')
        self.details=tk.Text(results,wrap='word',font=('맑은 고딕',11));self.details.pack(fill='both',expand=True)
        bottom=ttk.Frame(frame);bottom.pack(fill='x',pady=(12,0))
        self.execute=ttk.Button(bottom,text='검사하고 새 문서 만들기',command=self.start);self.execute.pack(side='left')
        ttk.Button(bottom,text='결과 폴더 열기',command=self.open_result).pack(side='left',padx=8)
        ttk.Label(frame,textvariable=self.status,wraplength=950).pack(anchor='w',pady=8)
        root.after(150,self.poll)
        root.protocol('WM_DELETE_WINDOW',self.close)

    def choose(self,var,kind):
        if self.busy:return
        path=filedialog.asksaveasfilename(title='새 결과 폴더 이름 지정',confirmoverwrite=True) if kind=='directory' else filedialog.askopenfilename(filetypes=[('문서','*.docx *.hwpx')])
        if path:var.set(path);self.plan=None

    def inspect(self):
        if self.busy:return
        try:
            a,b=Package(self.source.get()),Package(self.template.get())
            self.a=a.inspect()['nodes'];self.b=b.inspect()['nodes']
            for widget,nodes in [(self.left,self.a),(self.right,self.b)]:
                widget.delete(0,'end')
                for n in nodes:widget.insert('end',n['id']+'  '+(n['text'][:90] or '(빈 문단)'))
            self.plan={'schema_version':'1','source_sha256':sha(self.source.get()),'template_sha256':sha(self.template.get()),'slots':[],'protected_node_ids':[]}
            self.status.set('문단을 연결하세요. 모든 원문 내용이 연결되어야 실행할 수 있습니다.')
        except Exception as exc:messagebox.showerror('문서 분석 실패',str(exc))

    def connect(self):
        if self.busy or not self.plan:return
        if not self.left.curselection() or not self.right.curselection():return
        a=self.a[self.left.curselection()[0]];b=self.b[self.right.curselection()[0]]
        self.plan['slots']=[s for s in self.plan['slots'] if s['target_id']!=b['id'] and a['id'] not in s['source_node_ids']]
        self.plan['slots'].append({'target_id':b['id'],'expected_text':b['text'],'source_node_ids':[a['id']]})
        self.status.set(f"연결 {len(self.plan['slots'])}개. {a['id']} → {b['id']}")

    def protect(self):
        if self.busy or not self.plan or not self.right.curselection():return
        key=self.b[self.right.curselection()[0]]['id']
        if key not in self.plan['protected_node_ids']:self.plan['protected_node_ids'].append(key)
        self.status.set(key+' 보호 지정됨. 연결과 충돌하면 실행이 거절됩니다.')

    def clear(self):
        if self.plan and not self.busy:self.plan['slots']=[];self.status.set('연결을 초기화했습니다.')

    def load_plan(self):
        if self.busy:return
        path=filedialog.askopenfilename(filetypes=[('작업 계획','*.json')])
        if not path:return
        try:
            self.plan=json.loads(Path(path).read_text(encoding='utf-8-sig'))
            self.status.set('계획을 불러왔습니다. 실행 시 원문·서식 일치 여부를 검사합니다.')
        except Exception as exc:messagebox.showerror('계획 읽기 실패',str(exc))

    def start(self):
        if self.busy:return
        if self.plan is None or not all([self.source.get(),self.template.get(),self.output.get()]):
            messagebox.showinfo('입력 확인','원문·기준 서식·새 결과 폴더를 선택하고 문단을 연결하세요.');return
        plan=json.loads(json.dumps(self.plan));src=self.source.get();ref=self.template.get();out=self.output.get()
        backend={'한글 PDF':'hancom','Word PDF':'word'}.get(self.backend.get())
        self.busy=True;self.execute.state(['disabled']);self.status.set('문서 검사·편집 중입니다. PDF 출력은 시간이 더 걸릴 수 있습니다.')
        def work():
            try:self.events.put(('ok',run_pipeline(src,plan,out,ref,backend,60),out))
            except Exception as exc:self.events.put(('error',str(exc),None))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        try:
            kind,data,out=self.events.get_nowait();self.busy=False;self.execute.state(['!disabled'])
            self.tabs.select(1);self.details.delete('1.0','end')
            if kind=='ok':
                self.result_dir=out
                self.status.set('문서를 생성했습니다. 제출 전에 내용·배치를 확인하세요.')
                self.details.insert('end','문서 생성 완료 — 사람의 검토 필요\n결과 폴더: '+out+'\n미입력 항목: '+str(data.get('needs_input',[]))+'\nPDF 상태: '+data['rendering']['status']+'\n\n상세 검사 결과\n'+json.dumps(data,ensure_ascii=False,indent=2))
            else:self.status.set('실행 실패 — 원본은 유지됩니다.');self.details.insert('end',data)
        except queue.Empty:pass
        self.root.after(150,self.poll)

    def open_result(self):
        if self.result_dir and os.name=='nt':os.startfile(self.result_dir)

    def close(self):
        if self.busy:messagebox.showinfo('실행 중','파일 저장을 마칠 때까지 기다려 주세요.');return
        self.root.destroy()


def main():
    root=tk.Tk();App(root);root.mainloop()

if __name__=='__main__':main()
