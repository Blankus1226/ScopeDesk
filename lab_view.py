"""A compact last-reading panel and a separate, keyboard-accessible experiment window."""
import os, subprocess, threading, time, tkinter as tk
from tkinter import ttk,messagebox
from lab import FIELDS, NAMES, delta, fmt

FG='#f1f5fa'
DIM='#a1b1c6'
BG='#0d121a'
PANEL='#171e29'
GREEN='#52e4bd'

def narrate(text,silent=False):
    # Only fixed labels and formatted numeric readings are passed over stdin.
    script="""$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$v=[System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
$v.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::NotSet,[System.Speech.Synthesis.VoiceAge]::NotSet,0,[Globalization.CultureInfo]::GetCultureInfo('zh-CN'))
if ($env:SDS_SILENT -eq '1') {$v.SetOutputToNull()}
$v.Speak([Console]::In.ReadToEnd())
} finally {$v.Dispose()}
"""
    subprocess.run([os.path.join(os.environ['WINDIR'],'System32','WindowsPowerShell','v1.0','powershell.exe'),
                    '-NoProfile','-NonInteractive','-Command',script],
                   env=dict(os.environ,SDS_SILENT='1' if silent else '0'),
                   creationflags=subprocess.CREATE_NO_WINDOW,timeout=25,check=True,stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL,input=text.encode('utf8'))

class Lab:
    def __init__(self,a,parent,folder):
        self.a=a
        self.root=a.root
        self.folder=folder/'实验记录'
        self.pop=None
        self.latest={}
        self.current=self.old=None
        self.detail=None
        self.speaking=False
        self.ch=tk.StringVar(value='跟随仪器')
        self.cycles=tk.StringVar(value='3')
        p=a.p
        self.panel=a.frame(parent)
        self.panel.pack(side='bottom',fill='both',expand=True,padx=p(15),pady=(p(10),p(9)))
        a.frame(self.panel,'#2b3748',height=1).pack(fill='x')
        top=a.frame(self.panel)
        top.pack(fill='x',pady=(p(7),p(4)))
        a.label(top,'波形分析',15,FG,True).pack(side='left')
        self.stamp=a.label(top,'尚未测量',11)
        self.stamp.pack(side='left',padx=p(9))
        a.button(top,'详情  ›',self.open,size=12,control=False).pack(side='right')
        self.compact={}
        for pair in [('FREQ','PKPK'),('PER','RMS')]:
            row=a.frame(self.panel,BG)
            row.pack(fill='x',pady=(p(3),0))
            for i,key in enumerate(pair):
                row.columnconfigure(i,weight=1,uniform='reading')
                tile=a.frame(row,BG)
                tile.grid(row=0,column=i,sticky='ew',padx=p(6),pady=p(5))
                a.label(tile,FIELDS[key][0],11).pack(side='left')
                value=a.label(tile,'—',13,GREEN,True)
                value.pack(side='right')
                self.compact[key]=value
        self.tip=a.label(self.panel,'按 F6 测量，按 F7 保存图和表。',12,anchor='w',justify='left',wraplength=p(298))
        self.tip.pack(fill='x',pady=(p(7),0))
        self.root.bind('<F6>',lambda e:self.ask('survey'))
        self.root.bind('<F7>',lambda e:self.ask('record'))
        self.root.bind('<F4>',lambda e:self.open())

    def reset(self):
        self.current=self.old=None
        self.latest.clear()
        self.stamp.config(text='尚未测量')
        self.tip.config(text='按 F6 测量，按 F7 保存图和表。')
        for lab in self.compact.values():lab.config(text='—')
        if self.pop:self.pop.destroy()
        self.pop=None
        self.ch.set('跟随仪器')

    def feedback(self,msg):
        self.tip.config(text=msg)
        if self.pop:self.detail.config(text=msg)

    def ask(self,key):
        if not self.a.connected or 'connect' in self.a.pending:
            self.feedback('请先连接示波器。')
            return
        if 'voice' in self.a.pending or self.speaking:
            self.feedback('上一条指令正在执行，请稍候。')
            return
        ch=self.ch.get()[-1] if self.ch.get().startswith('CH') else '0'
        amount=int(self.cycles.get()) if key=='cycles' else 0
        desc=NAMES[key]
        self.feedback(desc+'…')
        self.a.assistant.dispatch(desc,f'lab {key} {ch} {amount}',[time.strftime('%H:%M:%S'),'按钮',desc,''])

    def display(self,op,r):
        self.old=self.latest.get(r.channel)
        self.current=self.latest[r.channel]=r
        self.stamp.config(text=r.channel+' · '+r.stamp.strftime('%H:%M:%S'))
        for k,l in self.compact.items():l.config(text=r.label(k))
        self.tip.config(text=r.recommend())
        if self.pop:self.paint()
        if op=='speak':self.speak(r)
        if op=='compare':self.tip.config(text=r.comparison(self.old))
    def speak(self,r):
        if self.speaking:return
        self.speaking=True
        mic=self.a.assistant.mic
        if mic:
            self.a.assistant.mic_label.config(text='播报中 · 暂停听写')
            self.pause(mic,'pause')
        def run():
            ok=True
            try:narrate(r.speech())
            except Exception:ok=False
            time.sleep(.5)
            self.a.events.put(('spoken',(mic,ok)))
        threading.Thread(target=run,daemon=True).start()
    def pause(self,mic,word):
        try:
            mic.proc.stdin.write(word+'\n')
            mic.proc.stdin.flush()
        except (OSError,ValueError):pass
    def spoken(self,mic,ok):
        self.speaking=False
        if mic and mic is self.a.assistant.mic:
            self.pause(mic,'resume')
            self.a.assistant.mic_label.config(text='聆听中',fg=GREEN)
        if not ok:self.feedback('播报失败，请检查 Windows 中文语音包和声音输出。')

    def finish(self,cmd,ok,msg):
        if not ok or not cmd.startswith(('lab survey','lab compare','lab speak')):
            self.feedback(msg)
        elif self.pop:self.detail.config(text=self.current.comparison(self.old))
        if ok and cmd.startswith('lab compare'):return self.current.comparison(self.old)
        return msg
    def report(self):
        from report_view import show
        show(self.a, self.folder)

    def browse(self):
        try:
            self.folder.mkdir(exist_ok=True,parents=True)
            os.startfile(self.folder)
        except OSError as ex:messagebox.showerror('实验记录',str(ex),parent=self.pop)
    def paint(self):
        r=self.current
        if not r:return
        self.head.config(text=r.channel+'  ·  '+r.stamp.strftime('%H:%M:%S')+'    时基 '+fmt(float(r.settings[':TIM:SCAL']),'s')+'/格')
        for k,(value,change) in self.rows.items():
            value.config(text=r.label(k))
            change.config(text=delta(r.values[k],self.old.values[k]) if self.old else '—')
        self.advice.config(text=('触发计频，周期由频率换算。' if r.counter and '触发计频' not in r.recommend() else '')+r.recommend())
        self.detail.config(text=r.comparison(self.old))
    def open(self):
        if self.pop:
            self.pop.lift()
            return
        a=self.a
        p=a.p
        win=self.pop=tk.Toplevel(self.root)
        win.title('实验助手  ·  SDS824X HD')
        win.configure(bg=BG)
        win.geometry(f'{p(680)}x{p(570)}')
        win.minsize(p(660),p(560))
        win.transient(self.root)
        def close(*args):
            win.destroy()
            self.pop=None
        win.protocol('WM_DELETE_WINDOW',close)
        win.bind('<Escape>',close)
        def row(gap=10,bg=BG):
            frame=a.frame(win,bg)
            frame.pack(fill='x',padx=p(20),pady=(p(gap),0))
            return frame
        top=row(16)
        a.label(top,'实验助手',20,FG,True).pack(side='left')
        self.head=a.label(top,'按「分析波形」读取六项参数',13)
        self.head.pack(side='right')
        bar=row()
        ttk.Combobox(bar,textvariable=self.ch,state='readonly',values=['跟随仪器','CH1','CH2','CH3','CH4'],
                     width=10,font=a.font(13)).pack(side='left',fill='y')
        for label,key in [('分析波形','survey'),('播报读数','speak'),('记录这一组','record')]:
            a.button(bar,label,lambda k=key:self.ask(k),control=False,color=GREEN if key=='record' else FG).pack(side='left',padx=(p(8),0),expand=True,fill='x')
        table=row(14,PANEL)
        self.rows={}
        for i,(k,fields) in enumerate([('',('测量项',''))]+list(FIELDS.items())):
            lab=a.label(table,fields[0],13)
            lab.grid(row=i,column=0,sticky='w',padx=p(16),pady=p(5))
            val=a.label(table,'读数' if not k else '—',14,GREEN if k else DIM,bool(k))
            val.grid(row=i,column=1,sticky='e',padx=p(16))
            change=a.label(table,'较本通道上次读数' if not k else '—',13)
            change.grid(row=i,column=2,sticky='e',padx=p(16))
            if k:self.rows[k]=(val,change)
        for c in range(3):table.columnconfigure(c,weight=1,uniform='tab')
        self.advice=a.label(row(12),'切换通道后重新测量。无有效读数时显示 —。',13,FG,wraplength=p(620),anchor='w',justify='left')
        self.advice.pack(fill='x')
        self.detail=a.label(row(4),'语音示例  ·  分析波形、对比上次、播报读数、记录这一组',12,GREEN,anchor='w',wraplength=p(620),justify='left')
        self.detail.pack(fill='x')
        tune=row(14)
        a.label(tune,'目标周期数',13).pack(side='left',padx=(0,p(6)))
        ttk.Combobox(tune,textvariable=self.cycles,state='readonly',width=4,values=list(range(1,11)),font=a.font(13)).pack(side='left',fill='y')
        for label,key in [('按周期调时基','cycles'),('触发电平居中','middle')]:
            a.button(tune,label,lambda k=key:self.ask(k),control=False).pack(side='left',fill='x',padx=(p(10),0),expand=True)
        a.label(row(10),'调节前会重新测量。时基取最接近的标准档位，触发居中采用最大值和最小值的中点。\\n调节后可在主窗口按 Ctrl+Z 撤回。运行中截图和读数依次采集，可能来自不同帧。'.replace('\\n','\n'),
                12,justify='left',anchor='w',wraplength=p(630)).pack(fill='x')
        foot=row(14)
        a.button(foot,'打开实验记录',self.browse,control=False).pack(side='left')
        a.button(foot,'复制读数',self.copy,control=False).pack(side='left',padx=p(8))
        a.button(foot,'实验报告',self.report,color=GREEN,control=False).pack(side='left')
        a.button(foot,'关闭',close,control=False).pack(side='right')
        self.paint()
    def copy(self):
        win=self.root
        now=self.current
        if not now:
            self.feedback('请先分析波形。')
            return
        keys=['时间','通道']+[f'{name} ({unit})' for name,unit in FIELDS.values()]
        vals=[now.stamp.isoformat(timespec='seconds'),now.channel]+[
            str(now.values[k]) if now.values[k] is not None else '' for k in FIELDS]
        win.clipboard_clear()
        win.clipboard_append('\t'.join(keys)+'\n'+'\t'.join(vals))
        self.feedback('已复制表头和读数，可以直接粘贴到 Excel。')
