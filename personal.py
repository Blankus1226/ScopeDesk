"""Personal spoken shortcuts, stored only after an explicit Save."""
import json, os, re, tempfile, unicodedata
from tkinter import ttk
import tkinter as tk
from pathlib import Path
from intent import ROOT, blocked
from scope_filter import screen, OTHER, REPORT
from terms import correct,Setting

FILE=ROOT/'个人口令.json'
TARGETS=('记录这一组','分析波形','播报读数','对比上次','截图','刷新屏幕','运行','停止','单次采集','关闭语音',
         '显示两个周期','显示三个周期','显示五个周期','触发居中','测一下频率','测一下峰峰值')

def clean(text):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',text)).strip('!。,.').casefold()

def validate(phrase,target):
    key=clean(phrase)
    if not 3<=len(key)<=24 or not re.fullmatch(r'[\u4e00-\u9fff0-9a-z]+',key):
        raise ValueError('请用 3 至 24 个字，避免标点或多句')
    if blocked(key) or OTHER.search(key) or REPORT.search(key):
        raise ValueError('请换一个不含否定、聊天或其他设备名称的口令')
    if screen(correct(key)).kind in ('direct','undo'):
        raise ValueError('这是已有指令，请换一个更特别的短语')
    if target not in TARGETS:
        d=screen(correct(target))
        if d.kind!='direct' or not isinstance(d.value,Setting) or not d.value.command.startswith(('pro ','lab ','wave ','measure ','read ',':CHAN',':TIM',':TRIG')):
            raise ValueError('请填写一条明确的面板口令，如「网格亮度设为40%」')
    return key

def load(path=FILE):
    pairs={}
    if path.exists():
        raw=json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(raw,dict):raise ValueError('格式应为口令与动作的对应表')
        for key,target in raw.items():
            if not isinstance(target,str):raise ValueError('无效口令')
            pairs[validate(key,target)]=target
    return pairs

def save(pairs,path=FILE):
    data={validate(k,v):v for k,v in pairs.items()}
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=path.parent,delete=False,suffix='.tmp') as tmp:
        json.dump(data,tmp,ensure_ascii=False,indent=2)
    try:os.replace(tmp.name,path)
    finally:Path(tmp.name).unlink(missing_ok=True)

def show(ai):
    w=ai.window('个人口令',640,525)
    if not w:return
    a=ai.a
    p=a.p
    def row(top=10):
        f=a.frame(w)
        f.pack(fill='x',padx=p(20),pady=(p(top),0))
        return f
    a.label(row(16),'教它听懂你的说法',18,'#f1f5fa',True).pack(side='left')
    a.label(row(7),'输入一个不常在聊天中出现的短语，例如「留个底」。下拉框可直接填完整的参数口令。\\n此窗口打开时，不会执行听到的口令。'.replace('\\n','\n'),12,justify='left',wraplength=p(580)).pack(anchor='w')
    r=row(14)
    example=tk.StringVar()
    entry=tk.Entry(r,textvariable=example,fg='white',bg='#263243',font=a.font(15),relief='flat',insertbackground='white')
    entry.pack(side='left',fill='both',expand=True)
    active=ai.mic is not None
    def receive(text):
        example.set(text)
        tip.config(text='请核对文字和动作，再点「保存口令」。')
        ai.enroll=None
    def listen():
        if a.lab.speaking:return
        if ai.mic is None:ai.toggle()
        if ai.mic:
            ai.enroll=receive
            tip.config(text='看到顶部的「聆听中」后说一次口令。')
        else:tip.config(text='无法启动麦克风，可直接输入。')
    a.button(r,'试说一句',listen,control=False).pack(side='left',padx=(p(8),0))
    r=row()
    dest=tk.StringVar(value=TARGETS[0])
    ttk.Combobox(r,values=TARGETS,textvariable=dest,font=a.font(14),state='normal').pack(side='left',expand=True,fill='both')
    def update(remove=False):
        try:
            data=load()
            if remove:
                key=clean(example.get())
                if key not in data:raise ValueError('请先选择要移除的口令')
                del data[key]
            else:
                key=validate(example.get(),dest.get())
                if key in data and data[key]!=dest.get():raise ValueError('此口令已绑定其他操作，请先移除再保存')
                data[key]=dest.get()
            save(data)
            ai.aliases=data
            ai.enroll=None
            refresh()
            tip.config(text='已移除' if remove else '已保存。关闭窗口后就可以使用。')
            example.set('')
        except (ValueError,OSError) as err:tip.config(text=str(err)[:55])
    a.button(r,'保存口令',lambda:update(),color='#52e4bd',control=False).pack(side='left',padx=(p(8),0))
    tip=a.label(row(8),'整句匹配才会生效，口令只存文字，不保存录音。',12,'#52e4bd')
    tip.pack(anchor='w')
    lb=tk.Listbox(row(),font=a.font(14),height=8,bg='#0d121a',fg='white',selectbackground='#147765',bd=0,highlightthickness=0,exportselection=False)
    lb.pack(fill='x')
    keys=[]
    def refresh():
        lb.delete(0,'end')
        keys[:]=sorted(ai.aliases)
        for key in keys:lb.insert('end','   '+key+'    →    '+ai.aliases[key])
    def select(event):
        if lb.curselection():
            key=keys[lb.curselection()[0]]
            example.set(key)
            dest.set(ai.aliases[key])
    refresh()
    lb.bind('<<ListboxSelect>>',select)
    r=row(12)
    a.button(r,'移除口令',lambda:update(True),control=False).pack(side='left')
    def closed(event):
        if event.widget==w:
            ai.enroll=None
            if not active and ai.mic:ai.stop()
            ai.original.config(text='识别原文  ·  等待下一句' if ai.mic else '识别原文  ·  按 F9 开始听写')
    w.bind('<Destroy>',closed)
    a.button(r,'完成',w.done,color='#52e4bd',control=False).pack(side='right')