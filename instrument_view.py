"""Searchable controls. Both entry points use the same validated command objects."""
import tkinter as tk
from tkinter import ttk
import time,re
from instrument import SPECS,MEAS,Setting
from scope_voice import direct,LOCAL
from speech_panel import BG,PANEL,FG,GREEN,FIELD,RED,DIM

def scpi(line):
    line=line.strip()
    key,_,v=line.partition(' ')
    spec=SPECS.get(':'+key.upper().rstrip('?').lstrip(':'))
    if not spec:raise ValueError('仅接受上表列出的 SCPI 参数')
    if key.endswith('?') and not v:return spec.setting()
    if '?' in line or not v or not spec.editable:raise ValueError('请使用 KEY? 或 KEY 参数')
    v=v.strip()
    if spec.values:
        if spec.key.endswith(':PROB') and v.upper().startswith(('VAL,','VALUE,')):
            amount=float(v.split(',',1)[1])
            if not amount.is_integer():raise ValueError('倍率档位无效')
            v=str(int(amount))
        return spec.setting(v)
    if not re.fullmatch(r'[+-]?\d*\.?\d+(?:[eE][+-]?\d+)?',v):raise ValueError('SCPI 数值使用基本单位')
    return spec.setting(format(float(v),'.14f').rstrip('0').rstrip('.')+spec.unit)

class Editor:
    def __init__(self,a):
        self.a=a
        self.win=None
        a.root.bind('<F3>',lambda e:self.open())
    def close(self,event=None):
        if self.win:self.win.destroy()
        self.win=None
    def report(self,ok,msg):
        if self.win:self.status.config(text=msg,fg=GREEN if ok else RED)
    def send(self,setting):
        a=self.a
        if not a.connected or 'connect' in a.pending:return self.report(False,'请先连接仪器')
        if 'voice' in a.pending:return self.report(False,'请等上一个操作完成')
        self.report(True,'正在执行  '+setting.title)
        a.assistant.dispatch(setting.title,setting.command,[time.strftime('%H:%M:%S'),'面板',setting.title,''])
    def open(self):
        if self.win:
            self.win.deiconify()
            self.win.lift()
            return
        a=self.a
        p=a.p
        w=self.win=tk.Toplevel(a.root)
        w.title('完整控制与语音手册  ·  SDS824X HD')
        w.configure(bg=BG)
        w.geometry(f'{p(910)}x{p(665)}')
        w.minsize(p(830),p(625))
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda e:a.assistant.cancel() if a.assistant.suggested else self.close())
        w.bind('<Control-z>',a.assistant.undo)
        w.bind('<F8>',lambda e:a.request('save'))
        w.bind('<F9>',lambda e:a.assistant.toggle())
        def row(parent,gap=10,**kw):
            f=a.frame(parent,parent['bg'])
            f.pack(fill='x',padx=p(16),pady=(p(gap),0),**kw)
            return f
        def button(f,label,fn,prime=False):
            b=a.button(f,label,fn,bg=GREEN if prime else FIELD,color=BG if prime else FG,control=False)
            b.pack(side='right',padx=(p(7),0))
            return b
        def entry(parent,var):
            e=tk.Entry(parent,textvariable=var,font=a.font(14),bg=FIELD,fg=FG,insertbackground=GREEN,relief='flat')
            e.pack(side='left',fill='both',expand=True,ipady=p(6))
            return e
        header=row(w,16)
        a.label(header,'完整控制与语音手册',19,FG,True).pack(side='left')
        a.label(header,'F9 听写    ·    Ctrl+Z 撤回',12).pack(side='left',padx=p(14))
        button(header,'实验助手',a.lab.open)
        button(header,'撤回',a.assistant.undo)
        bottom=a.frame(w)
        bottom.pack(side='bottom',fill='x',padx=p(16),pady=p(14))
        spoken=a.label(bottom,'',13,FG,anchor='w')
        spoken.pack(fill='x',padx=p(14),pady=(p(8),0))
        def transcript():
            if w!=self.win:return
            spoken.config(text=a.assistant.original.cget('text')[:74])
            info=a.assistant.info.cget('text')
            if a.assistant.suggested or a.assistant.thinking or info!=self.last_hint:
                if not info.startswith('正在执行') or a.assistant.thinking:self.report(a.assistant.info.cget('fg')!=RED,info)
            self.last_hint=info
            w.after(120,transcript)
        self.last_hint=a.assistant.info.cget('text')
        w.after(100,transcript)
        self.status=a.label(bottom,'选择参数后可读取当前值。语音结果也会显示在这里。',13,GREEN,anchor='w',justify='left',wraplength=p(790))
        self.status.pack(fill='x',padx=p(14),pady=(p(5),p(9)))
        area=a.frame(w,BG)
        area.pack(fill='both',expand=True,padx=p(16),pady=(p(14),0))
        left=a.frame(area,width=p(298))
        left.pack(side='left',fill='y')
        left.pack_propagate(False)
        right=a.frame(area)
        right.pack(side='left',fill='both',expand=True,padx=(p(12),0))
        group=tk.StringVar(value='全部')
        search=tk.StringVar()
        f=row(left,14)
        groups=['全部',*dict.fromkeys(s.group for s in SPECS.values())]
        ttk.Combobox(f,values=groups,textvariable=group,state='readonly',width=9,font=a.font(13)).pack(side='left',padx=(0,p(8)))
        entry(f,search)
        count=a.label(row(left),'搜索参数名、指令或选项',12)
        count.pack(anchor='w')
        box=a.frame(left,BG)
        box.pack(fill='both',expand=True,padx=p(12),pady=p(10))
        lb=tk.Listbox(box,font=a.font(14),bg=BG,fg=FG,selectbackground='#116356',selectforeground=FG,
                      bd=0,highlightthickness=0,activestyle='none',exportselection=False)
        scroll=ttk.Scrollbar(box,command=lb.yview)
        scroll.pack(side='right',fill='y')
        lb.config(yscrollcommand=scroll.set)
        lb.pack(fill='both',expand=True)
        title=a.label(row(right,16),'',19,FG,True)
        title.pack(side='left')
        key=a.label(row(right,5),'',12)
        key.pack(anchor='w')
        f=row(right,14)
        val=tk.StringVar()
        def apply(query=False):
            if not current:return
            if not query and not val.get().strip():return self.report(False,'请填写目标值')
            try:self.send(current.setting('' if query else val.get().strip()))
            except (ValueError,OverflowError) as exc:self.report(False,str(exc))
        action=button(f,'应用设置',apply,True)
        button(f,'读当前值',lambda:apply(True))
        combo=ttk.Combobox(f,textvariable=val,width=13,font=a.font(14))
        combo.pack(side='left',expand=True,fill='both')
        combo.bind('<MouseWheel>',lambda e:'break')
        combo.bind('<Return>',lambda e:apply())
        note=a.label(row(right),'',12,anchor='w',wraplength=p(440),justify='left')
        note.pack(fill='x')
        say=a.label(row(right,12),'',14,GREEN,anchor='w',wraplength=p(440),justify='left')
        say.pack(fill='x')
        items=[]
        current=None
        def show(event=None):
            nonlocal current
            if not lb.curselection():return
            current=items[lb.curselection()[0]]
            s=current
            title.config(text=s.name)
            key.config(text=s.key+'   ·   '+s.group)
            combo.config(values=list(s.values),state='readonly' if s.values else 'normal' if s.editable else 'disabled')
            val.set(next(iter(s.values),s.example))
            action.config(state='normal' if s.editable else 'disabled')
            note.config(text=(f'带单位输入，范围 {s.lo:g} 到 {s.hi:g} {s.unit}' if s.example else
                              '可选档位以仪器回读为准。' if s.editable else '只读参数'))
        def example(*_):
            if not current:return
            say.config(text='可说「查询'+current.name+'」'+(' 或「'+current.say(val.get())+'」' if current.editable else ''))
        val.trace_add('write',example)
        def refresh(*_):
            nonlocal current
            items[:]=[s for s in SPECS.values() if (group.get() in ('全部',s.group)) and
                search.get().strip().casefold() in (' '.join([s.group,s.key,*s.names,*s.values,*s.values.values()])).casefold()]
            lb.delete(0,'end')
            for s in items:lb.insert('end','  '+s.group+'   /   '+s.name)
            count.config(text=f'{len(items)} 项   ·   搜索参数、SCPI 或选项')
            if items:
                lb.selection_set(0)
                show()
            else:
                current=None
                title.config(text='没有匹配项')
                key.config(text='')
                note.config(text='')
                say.config(text='')
                combo.config(state='disabled')
                action.config(state='disabled')
        group.trace_add('write',refresh)
        search.trace_add('write',refresh)
        lb.bind('<<ListboxSelect>>',show)
        refresh()
        a.frame(row(right,17),'#334050',height=1).pack(fill='x')
        a.label(row(right,13),'通道测量与导出',15,FG,True).pack(anchor='w')
        f=row(right)
        src=tk.StringVar(value='测量源')
        meas=tk.StringVar(value='频率')
        for variable,values in [(src,['测量源','CH1','CH2','CH3','CH4']),(meas,[n for n,u in MEAS.values()])]:
            ttk.Combobox(f,textvariable=variable,values=values,width=8,state='readonly',font=a.font(13)).pack(side='left',fill='y',padx=(0,p(8)))
        def read(wave=False):
            c='' if src.get()=='测量源' else src.get()
            self.send(direct('导出'+c+'波形数据' if wave else '测量'+c+meas.get()))
        button(f,'导出波形 CSV',lambda:read(True))
        button(f,'测量',read)
        a.label(row(right,8),'可说「测量通道一峰峰值」「导出通道一波形数据」',12,GREEN).pack(anchor='w')
        a.frame(row(right,15),'#334050',height=1).pack(fill='x')
        a.label(row(right,12),'SCPI 单条指令   ·   限上表参数',14,FG,True).pack(anchor='w')
        f=row(right)
        line=tk.StringVar(value=':ACQ:SRAT?')
        def run():
            try:self.send(scpi(line.get()))
            except (ValueError,OverflowError) as e:self.report(False,str(e))
        button(f,'发送',run)
        entry(f,line).bind('<Return>',lambda e:run())
        a.label(row(right,8),'例  :TIM:SCAL?    或    :TIM:SCAL 5E-5     ·     使用秒、伏、赫兹等基本单位',12).pack(anchor='w')
