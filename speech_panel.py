"""Visible transcript and model controls for ScopeDesk."""
import re, json, queue, subprocess, threading, time, os, sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from terms import Setting,correct,explicit,shortcut
from scope_filter import screen
import personal
from intent import ROOT, Engine, MODELS, LARGE, CUSTOM, ACTIONS, WAKE, candidates, normalize, endpoint, RULES

BG='#0d121a'
PANEL='#171e29'
FIELD='#263243'
DIM='#a1b1c6'
FG='#f1f5fa'
GREEN='#52e4bd'
RED='#ff898e'
TRANSCRIBE='只转写，不调用模型'
PREFS=ROOT/'speech-settings.json'
ASR_DIR=Path(os.environ.get('SCOPEDESK_ASR_DIR',str(ROOT/'local-ai')))
ASR_SCRIPT=ROOT/'transcribe.py'
ASR_FILES=('model.int8.onnx','tokens.txt','silero_vad.onnx')

class Mic:
    def __init__(self,events):
        python=os.environ.get('SCOPEDESK_ASR_PYTHON')
        exe=Path(python).expanduser() if python else ROOT/'.ai-env'/'Scripts'/'python.exe'
        if not exe.exists():
            if getattr(sys,'frozen',False):
                raise OSError('未找到离线转写环境 .ai-env。请按 docs/AI_SETUP.md 配置，或改用文字输入。')
            exe=Path(sys.executable)
        if not exe.exists():raise OSError('未找到 ASR 的 Python 运行环境：'+str(exe))
        if not ASR_SCRIPT.exists():raise OSError('未找到 transcribe.py：'+str(ASR_SCRIPT))
        self.events=events
        self.proc=subprocess.Popen([str(exe),'-I',str(ASR_SCRIPT)],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            encoding='utf-8',errors='replace',cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ,SCOPEDESK_ASR_DIR=str(ASR_DIR)))
        threading.Thread(target=self.listen,daemon=True).start()
    def listen(self):
        for line in self.proc.stdout:
            self.events.put((self,line.strip()))
        self.events.put((self,'END'))
    def stop(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=.8)
        except (OSError,subprocess.TimeoutExpired):
            if self.proc.poll() is None:self.proc.kill()

class Assistant:
    def __init__(self,app,header,left):
        self.a=app
        self.root=app.root
        self.engine=Engine()
        self.inbox=queue.Queue()
        self.jobs=queue.Queue()
        self.generation=0
        self.thinking=False
        self.ready=False
        self.loading=0
        self.mic=None
        self.closing=False
        self.suggested=None
        self.enroll=None
        try:self.aliases=personal.load()
        except (OSError,ValueError):self.aliases={}
        self.history=[]
        self.keep=False
        self.rounds=4
        self.window_tokens=3072
        self.entered=0
        self.editing=False
        self.draft=False
        self.partial=False
        self.meter=0
        self.dialog=None
        self.last_execution=('',0)
        self.pref={'mode':RULES,'wake':True,'base':'http://127.0.0.1:11434/v1','name':'qwen3:8b'}
        try:
            conf=json.loads(PREFS.read_text(encoding='utf8'))
            if conf.get('mode') == '本机 · Qwen3 8B':
                conf['mode'] = LARGE
            if conf.get('mode') in (*MODELS,RULES,TRANSCRIBE):self.pref.update(conf)
        except (OSError,ValueError,AttributeError):pass
        self.secret=''
        self.build(header,left)
        threading.Thread(target=self.work,daemon=True).start()
        self.root.bind('<Control-z>',self.undo)
        self.root.bind('<Escape>',self.cancel)
        self.root.bind('<F9>',lambda e:self.toggle())
        self.timer = self.root.after(80,self.pump)

    def build(self,header,left):
        a=self.a
        p=a.p
        self.button=a.button(header,'开启转写  F9',self.toggle,control=False)
        self.button.pack(side='left',padx=(p(10),p(7)))
        a.button(header,'模型设置',self.configure,control=False).pack(side='left')
        a.button(header,'个人口令',lambda:personal.show(self),control=False).pack(side='left',padx=(p(7),0))
        self.mic_label=a.label(header,'麦克风已关闭',12)
        self.mic_label.pack(side='left',padx=p(10))
        block=a.frame(left)
        block.pack(side='bottom',fill='x',pady=(p(10),0))
        line=a.frame(block)
        line.pack(fill='x',padx=p(15),pady=(p(8),p(6)))
        a.label(line,'自动解析',14,FG,True).pack(side='left')
        self.model_label=a.label(line,self.pref['mode'],12)
        self.model_label.pack(side='left',padx=p(12))
        self.history_btn=a.button(line,'上下文 · 关',self.show_history,size=12,control=False)
        self.history_btn.pack(side='right')
        self.policy=a.label(line,'',12)
        self.policy.pack(side='right',padx=p(10))
        self.set_policy()
        self.original=a.label(block,'识别原文  ·  按 F9 开始听写',14,DIM,anchor='w',justify='left',wraplength=p(620))
        self.original.pack(fill='x',padx=p(15),pady=(0,p(7)))
        row=a.frame(block)
        row.pack(fill='x',padx=p(15))
        a.button(row,'撤回',self.undo,color='#f9d65c',control=False).pack(side='right',padx=(p(7),0))
        self.execute=a.button(row,'确认执行',self.confirm,color=GREEN,control=False)
        self.execute.pack(side='right',padx=(p(7),0))
        self.execute.config(state='disabled')
        a.button(row,'提交',self.parse_typed,control=False).pack(side='right',padx=(p(7),0))
        self.line=tk.StringVar()
        self.entry=tk.Entry(row,textvariable=self.line,relief='flat',font=a.font(15),fg=FG,
                            bg=FIELD,insertbackground=GREEN,selectbackground='#147765')
        self.entry.pack(side='left',fill='both',expand=True,ipadx=p(6))
        self.entry.bind('<Return>',lambda e:self.parse_typed())
        self.entry.bind('<Escape>',lambda e:self.root.focus_set())
        self.line.trace_add('write',self.edited)
        self.info=a.label(block,'试说「分析波形」「显示三个周期」「记录这一组」 · F4 实验助手 · Ctrl+Z 撤回',12)
        self.info.pack(fill='x',padx=p(15),pady=(p(6),p(9)))
        self.info.configure(anchor='w')

    def set_policy(self):
        self.policy.config(text=('只转写' if self.pref['mode']==TRANSCRIBE else
                         '明确指令自动执行' if self.pref['wake'] else '每次手动确认'))
    def hint(self,text,color=DIM):
        self.info.config(text=str(text).replace('\n',' ')[:68],fg=color)
    def invalidate(self):
        self.generation+=1
        self.thinking=False
        self.suggested=None
        self.execute.config(state='disabled')
    def edited(self,*args):
        self.invalidate()
        if not self.editing:
            self.draft=bool(self.line.get().strip())
            self.hint('文字已编辑，按回车提交。')
    def fill(self,text):
        self.editing=True
        self.draft=False
        self.line.set(text)
        self.editing=False
        self.entry.xview_moveto(0)
    def toggle(self):
        if self.a.lab.speaking and not self.mic:
            self.hint('等播报结束后再开启听写。')
            return
        if self.mic:
            self.stop()
            return
        if self.closing:return
        self.invalidate()
        missing=[name for name in ASR_FILES if not (ASR_DIR/name).exists()]
        if missing:
            self.hint('未找到离线语音模型，请按 docs/AI_SETUP.md 安装，或改用文字输入。',RED)
            return
        try:
            self.mic=Mic(self.inbox)
        except OSError as ex:
            self.hint('无法启动离线转写：'+str(ex),RED)
            return
        self.ready=False
        self.loading=time.monotonic()
        self.mic_label.config(text='正在加载 SenseVoice…',fg=DIM)
        self.button.config(text='取消转写  F9')
        self.root.focus_set()
        if self.pref['mode'] in MODELS:
            self.jobs.put(('warm',self.generation,'',self.cfg(),False,None,(),self.window_tokens))
            self.model_label.config(text=self.pref['mode']+' · 加载中')
        self.hint('麦克风正在启动。出现「聆听中」后说话，停顿后自动解析。')
    def stop(self):
        self.invalidate()
        old,self.mic=self.mic,None
        self.button.base=FIELD
        self.button.config(text='开启转写  F9',fg=FG,bg=FIELD)
        self.partial=False
        self.mic_label.config(text='麦克风已关闭',fg=DIM)
        if old:old.stop()
        self.hint('已停止转写，文字可编辑。按回车重新解析。')
    def cfg(self):
        return self.pref['mode'],self.pref['base'],self.pref['name'],self.secret
    def parse_typed(self):
        text=self.line.get().strip()
        if not text:
            self.hint('请先输入一句操作要求，或按 F9 开启麦克风。')
            return
        self.root.focus_set()
        self.submit(correct(text),False)
    def clear_text(self):
        self.fill('')
        if not self.partial:
            self.original.config(text='识别原文  ·  '+('等待下一句' if self.mic else '已清空'),fg=DIM)

    def discard(self,reason='未识别到示波器操作，已忽略'):
        self.invalidate()
        self.clear_text()
        self.hint(reason)

    def remember(self,row):
        if self.keep:
            self.history.insert(0,row)
            del self.history[self.rounds:]

    def submit(self,text,spoken):
        if self.pref['mode']==TRANSCRIBE:
            self.fill(text)
            self.remember([time.strftime('%H:%M:%S'),'语音' if spoken else '文字',text,'只转写'])
            self.hint('只转写模式，不解析或执行。')
            return
        if normalize(text).strip('。！!,，') in ('确认执行','示波器确认执行','确定执行','确认操作') and self.suggested:
            self.confirm()
            return
        if normalize(text).strip('。！!,，') in ('取消执行','取消操作','取消指令','取消识别'):
            self.cancel()
            return
        past=self.context()
        decision=screen(text,past)
        if decision.kind=='undo':
            self.undo()
            return
        if decision.kind in ('ignore','invalid'):
            # Do not let room conversation erase an unsubmitted keyboard draft.
            if spoken and self.draft:
                self.original.config(text='识别原文  ·  已忽略',fg=DIM)
                return
            self.discard('未执行  ·  '+decision.value if decision.kind=='invalid' else '未识别到示波器操作，已忽略')
            return
        self.invalidate()
        row=[time.strftime('%H:%M:%S'),'语音' if spoken else '文字',text,'待解析']
        self.fill(text)
        self.entered=time.monotonic()
        if decision.kind=='direct':
            self.result('local',self.generation,text,self.cfg(),spoken,row,decision.value,0)
            return
        if self.pref['mode']==RULES:
            self.hint('这句话需要模型解析，请在「模型设置」启用本地模型或接口。',RED)
            return
        if self.pref['mode']==CUSTOM and spoken and not WAKE.match(text):
            self.discard('未唤醒 OpenAI 兼容接口，已忽略。请以「示波器」开头。')
            return
        self.thinking=True
        self.hint('模型正在判断操作…',GREEN)
        self.jobs.put(('infer',self.generation,text,self.cfg(),spoken,row,past,self.window_tokens))

    def context(self):
        if not self.keep:return ()
        items=[]
        for row in reversed(self.history[:self.rounds]):
            if row[3] in ('未发送','编辑中，未执行','只转写','待解析','已被新输入替代','解析失败'):continue
            response=row[3].removeprefix('已提交 · ').split(' · ')[0].replace(' ','')
            if response not in [name.replace(' ','') for name,action in ACTIONS.values()]:response='无操作'
            items.append((row[2],response))
        return tuple(items)

    def work(self):
        while True:
            kind,num,text,cfg,spoken,row,past,window=self.jobs.get()
            if kind=='quit':return
            if kind=='release':
                self.engine.stop()
                continue
            if num!=self.generation:
                if row:row[3]='已被新输入替代'
                continue
            try:
                start=time.monotonic()
                if kind=='warm':
                    self.engine.start(cfg[0],window)
                    self.engine.infer('截屏',cfg,window=window)
                    code='Z'
                else:
                    # Only a local server receives the last read-back, without device identifiers.
                    st=getattr(self.a,'settings',{}) if cfg[0] in MODELS else {}
                    code=self.engine.infer(text,cfg,past,window,state=st)
                self.inbox.put(('result',(kind,num,text,cfg,spoken,row,code,time.monotonic()-start)))
            except Exception as exc:
                self.inbox.put(('failure',(num,cfg,str(exc),row)))

    def result(self,kind,num,text,cfg,spoken,row,code,elapsed):
        if cfg!=self.cfg():return
        if kind!='local' and cfg[0] in MODELS:
            self.model_label.config(text=cfg[0]+(' · '+self.engine.device if self.engine.device else ''),fg=DIM)
        if kind=='warm':
            if num==self.generation and self.mic and self.ready and not self.line.get():self.hint('正在聆听，说完一句后自动解析。',GREEN)
            return
        if num!=self.generation:
            row[3]='已被新输入替代'
            return
        self.thinking=False
        if not isinstance(code,Setting) and code not in ACTIONS:
            self.discard()
            return
        description,action=(code.title,code.command) if isinstance(code,Setting) else ACTIONS[code]
        self.remember(row)
        row[3]=description+' · 待确认'
        self.suggested=(code,row,num)
        self.execute.config(state='normal')
        self.hint(f'建议  {description}    ·    点击「确认执行」应用',GREEN)
        clean=normalize(text)
        direct=shortcut(clean)==code and not isinstance(code,Setting) and code!='I'
        if (self.pref['wake'] and (not spoken or self.mic) and
            (direct or explicit(clean,code,candidates(clean)) or
             (isinstance(code,Setting) and action.startswith(('measure ','read ','lab ','pro ','ui ','wave ')))) and
            time.monotonic()-self.entered<8 and not self.dialog and
            not self.root.grab_current() and not self.a.closing):
            self.hint('即将执行  '+description+'    ·    Esc 取消',GREEN)
            self.root.after(550,lambda:self.confirm(True) if self.generation==num and not self.dialog and not self.root.grab_current() else None)

    def confirm(self,automatic=False):
        if not self.suggested:return
        code,row,num=self.suggested
        if num!=self.generation:return
        desc,action=(code.title,code.command) if isinstance(code,Setting) else ACTIONS[code]
        if action=='mute':
            self.stop()
            row[3]='已关闭麦克风'
            self.clear_text()
            self.hint('已关闭麦克风',GREEN)
            return
        if automatic and self.last_execution[0]==action and time.monotonic()-self.last_execution[1]<2:
            if self.keep and self.history and self.history[0] is row:self.history.pop(0)
            self.discard('重复操作已跳过')
            return
        if action.startswith('ui '):
            self.clear_text()
            row[3]='已提交 · '+desc
            self.local_action(action.split()[1],desc)
            return
        self.dispatch(desc,action,row)

    def local_action(self,key,title):
        a=self.a
        actions={'report':a.lab.report, 'devices':a.devices, 'controls':a.editor.open,'hide':a.editor.close,'lab':a.lab.open,'folder':a.folder,
                 'records':a.lab.browse,'last':lambda:a.open_last(None),'copy':a.lab.copy,
                 'live':lambda:a.auto.set(True),'pause':lambda:a.auto.set(False),
                 'connect':lambda:a.request('connect'),'model':self.configure,
                 'alias':lambda:personal.show(self),'history':self.show_history,
                 'hidelab':lambda:a.lab.pop.event_generate('<Escape>') if a.lab.pop else None}
        if key=='last' and not a.last_file:return self.hint('本次尚未截图')
        if key=='copy' and not a.lab.current:return self.hint('请先分析波形')
        self.hint(title,GREEN)
        actions[key]()

    def dispatch(self,desc,action,row):
        if not self.a.connected or 'connect' in self.a.pending:
            self.hint('请先连接示波器。',RED)
            return
        self.invalidate()
        self.last_execution=(action,time.monotonic())
        row[3]='已提交 · '+desc
        ticket=(self.generation,row,desc,action)
        self.a.request('voice',(ticket,desc,action))
        self.hint('正在执行  '+desc,GREEN)

    def finished(self,ticket,ok,message):
        generation,row,desc,cmd=ticket
        row[3]=('已提交 · ' if ok else '未完成 · ')+desc
        if generation!=self.generation:return
        if ok:
            self.clear_text()
            if self.keep and cmd=='undo':self.history.clear()
        self.hint(message,GREEN if ok else RED)

    def cancel(self,event=None):
        self.invalidate()
        self.root.focus_set()
        self.clear_text()
        if 'voice' in self.a.pending:
            count, running = self.a.cancel_queued()
            if count:
                self.last_execution = ('', 0)
            status = '有指令已开始，无法中断，请核对仪器。' if running else '请核对已完成的操作。'
            self.hint(f'已取消 {count} 条排队指令。' + status)
        else:
            self.hint('待执行的指令已取消。已完成的操作请用「撤回」。')

    def undo(self,event=None):
        if self.dialog:return
        if self.suggested or self.thinking:
            self.cancel()
            if 'voice' not in self.a.pending:self.hint('已取消本次识别，未修改仪器。')
            return
        self.dispatch('撤回上一步','undo',[time.strftime('%H:%M:%S'),'操作','撤回',''])

    def transcript(self,text):
        self.partial=False
        self.original.config(text='识别原文  ·  '+text[:100],fg=FG)
        if self.dialog:
            if getattr(self,'enroll',None):self.enroll(text)
            self.hint('正在设置或查看记录，语音不会触发操作。')
            return
        target=getattr(self,'aliases',{}).get(personal.clean(text))
        self.submit(target if target and self.pref['mode']!=TRANSCRIBE else correct(text),True)

    def pump(self):
        if self.closing:return
        try:
            while not self.inbox.empty():
                src,msg=self.inbox.get_nowait()
                if src=='result':self.result(*msg)
                elif src=='failure':
                    num,cfg,err,row=msg
                    if row:row[3]='解析失败'
                    if cfg==self.cfg():
                        self.model_label.config(text=cfg[0]+' · 异常',fg=RED)
                        if num==self.generation:
                            self.thinking=False
                            self.hint('解析失败，未执行。'+err,RED)
                elif src is self.mic:
                    kind,_,data=msg.partition(' ')
                    if self.a.lab.speaking and kind not in ('ERR','END','READY'):continue
                    if kind=='READY':
                        self.ready=True
                        self.hint('正在聆听，说完一句后自动解析。',GREEN)
                        self.button.base='#104438'
                        self.button.config(text='● 关闭转写  F9',fg=GREEN,bg='#104438')
                        self.mic_label.config(text='聆听中',fg=GREEN)
                    elif kind=='LEVEL':
                        self.mic_label.config(text='聆听中  '+'▮'*min(6,int(data)//8))
                    elif kind=='SPEAK':
                        self.mic_label.config(text='检测到说话…',fg=GREEN)
                    elif kind=='PART':
                        self.partial=True
                        self.original.config(text='正在听写  ·  '+data[:100],fg=GREEN)
                    elif kind=='EMPTY':
                        self.partial=False
                        self.original.config(text='未听清，请靠近麦克风再说一次。',fg=DIM)
                    elif kind=='TEXT':
                        self.transcript(data)
                    elif kind in ('ERR','END'):
                        self.stop()
                        self.hint('转写已停止，请检查默认麦克风及权限。'+data,RED)
            if self.mic and not self.ready and time.monotonic()-self.loading>35:
                self.stop()
                self.hint('麦克风启动超时，请检查默认输入设备，按 F9 重试。',RED)
        finally:self.timer = self.root.after(80,self.pump)

    def close(self):
        self.closing=True
        self.root.after_cancel(self.timer)
        self.stop()
        self.jobs.put(('quit',0,'',(),False,None,(),self.window_tokens))
        self.engine.close()

    def window(self,title,width,height):
        if self.dialog:
            self.dialog.lift()
            return None
        self.invalidate()
        a=self.a
        w=self.dialog=tk.Toplevel(self.root)
        w.configure(bg=PANEL)
        w.title(title)
        w.transient(self.root)
        w.geometry(f'{a.p(width)}x{a.p(height)}+{max(0,self.root.winfo_rootx()+a.p(110))}+{max(0,self.root.winfo_rooty()+a.p(60))}')
        def done():
            self.dialog=None
            w.destroy()
            self.root.focus_set()
        w.protocol('WM_DELETE_WINDOW',done)
        w.bind('<Escape>',lambda e:done())
        w.done=done
        return w

    def show_history(self):
        if not self.keep:
            self.configure()
            return
        w=self.window(f'转写记录 · 最多 {self.rounds} 轮 · {self.window_tokens} tokens',750,450)
        if not w:return
        a=self.a
        p=a.p
        line=a.frame(w)
        line.pack(side='bottom',fill='x',padx=p(14),pady=p(12))
        lb=tk.Listbox(w,bg=BG,fg=FG,relief='flat',font=a.font(14),selectbackground='#147765',
                      bd=0,highlightthickness=0,exportselection=False)
        lb.pack(fill='both',expand=True,padx=p(14),pady=(p(14),0))
        data=[]
        def refresh():
            if self.dialog!=w:return
            latest=['   '.join(row[:3])+'    ·    '+row[3] for row in self.history]
            if data!=latest:
                data[:]=latest
                lb.delete(0,'end')
                for text in data:lb.insert('end',text)
            w.after(400,refresh)
        refresh()
        def restore(*args):
            idx=lb.curselection()
            if idx and idx[0]<len(self.history):
                self.fill(self.history[idx[0]][2])
                w.done()
                self.hint('已载入记录，按回车解析。')
        lb.bind('<Double-Button-1>',restore)
        a.button(line,'载入选中文字',restore,control=False).pack(side='right')
        a.button(line,'清空记录',self.history.clear,control=False).pack(side='left')
        def change_context():
            w.done()
            self.configure()
        a.button(line,'上下文设置',change_context,control=False).pack(side='left',padx=p(6))
        a.label(line,'打开记录时只转写，不执行',12).pack(side='left',padx=p(10))

    def configure(self):
        w=self.window('语音与模型设置',650,645)
        if not w:return
        a=self.a
        p=a.p
        def line(gap=10):
            r=a.frame(w)
            r.pack(fill='x',padx=p(20),pady=(p(gap),0))
            return r
        a.label(line(16),'选择如何处理文字指令',17,FG,True).pack(side='left')
        mode=tk.StringVar(value=self.pref['mode'])
        variants=[RULES,LARGE,CUSTOM,TRANSCRIBE]
        box=ttk.Combobox(line(),values=variants,textvariable=mode,state='readonly',font=a.font(14))
        box.pack(fill='x')
        caption=a.label(line(),' ',12,GREEN,justify='left',anchor='w')
        caption.pack(fill='x')
        fields=[]
        for title,value in [('接口地址',self.pref['base']),('模型名称',self.pref['name']),('API 密钥',self.secret)]:
            r=line()
            a.label(r,title,13,width=10,anchor='w').pack(side='left')
            entry=tk.Entry(r,bg=FIELD,fg=FG,disabledbackground=BG,disabledforeground='#798799',insertbackground=FG,
                           relief='flat',font=a.font(14),show='*' if title=='API 密钥' else '')
            entry.insert(0,value)
            entry.pack(side='left',fill='x',expand=True,ipady=p(6))
            fields.append(entry)
        def switch(*args):
            for x in fields:x.config(state='normal' if mode.get()==CUSTOM else 'disabled')
            caption.config(text={CUSTOM:'兼容 OpenAI Chat Completions。密钥仅在本次会话使用。',
                RULES:'只使用内置规则，不调用模型，适合纯离线使用。',
                LARGE:'本机 llama.cpp  ·  需自备模型，配置见 docs/AI_SETUP.md',
                TRANSCRIBE:'只在本机显示文字，不将内容交给任何模型。'}[mode.get()])
        box.bind('<<ComboboxSelected>>',switch)
        switch()
        keep=tk.BooleanVar(value=self.keep)
        rounds=tk.StringVar(value=str(self.rounds))
        window=tk.StringVar(value=str(self.window_tokens))
        r=line(16)
        tk.Checkbutton(r,text='记录上下文',variable=keep,font=a.font(14,True),bg=PANEL,fg=FG,
                       selectcolor=BG,activebackground=PANEL,activeforeground=GREEN).pack(side='left')
        a.label(r,'最近',13).pack(side='left',padx=(p(12),p(5)))
        nbox=ttk.Combobox(r,values=list(range(1,13)),width=4,state='readonly',textvariable=rounds,font=a.font(13))
        nbox.pack(side='left')
        a.label(r,'轮',13).pack(side='left',padx=p(5))
        a.label(r,'本地窗口',13).pack(side='left',padx=(p(12),p(5)))
        tbox=ttk.Combobox(r,values=[2048,3072,4096,8192],width=7,state='readonly',textvariable=window,font=a.font(13))
        tbox.pack(side='left')
        a.label(r,'tokens',12).pack(side='left',padx=p(5))
        def update_memory(*args):
            nbox.config(state='readonly' if keep.get() else 'disabled')
        keep.trace_add('write',update_memory)
        update_memory()
        a.label(line(7),'默认每句独立。开启后按最近轮数和窗口容量保留历史，关闭或切换接口即清空。\n重启后默认关闭。OpenAI 兼容接口开启上下文时也会收到保留的历史。',12,DIM,justify='left').pack(side='left')
        wake=tk.BooleanVar(value=self.pref['wake'])
        tk.Checkbutton(line(14),text='明确指令解析后自动执行（含手动提交，无需唤醒词）',variable=wake,font=a.font(14),
                    bg=PANEL,fg=FG,selectcolor=BG,activebackground=PANEL,activeforeground=GREEN).pack(side='left')
        a.label(line(4),'自动设置及语义不确定的指令需确认。说「撤回上一步」可恢复上次参数。\n'
                '常用口令：分析波形、显示三个周期、触发居中、记录这一组、播报读数。\n'
                'OpenAI 兼容接口仅接收需模型处理的已唤醒或手动提交的文字及操作说明。\n'
                '麦克风开启后，窗口最小化仍可转写。按 F9 关闭麦克风。',
                12,DIM,justify='left',anchor='w',wraplength=p(570)).pack(fill='x')
        status=a.label(line(8),'',12,RED)
        status.pack(side='left')
        def save():
            base,name,key=[x.get().strip() for x in fields]
            if mode.get()==CUSTOM:
                try:
                    endpoint(base)
                    if not name:raise ValueError('请填写模型名。')
                    if any(x in key for x in '\r\n'):raise ValueError('密钥不能含换行。')
                except ValueError as e:
                    status.config(text=str(e))
                    return
            if self.mic:self.stop()
            self.invalidate()
            if not keep.get() or self.cfg()!=(mode.get(),base,name,key):
                self.history.clear()
            self.keep=keep.get()
            self.rounds=int(rounds.get())
            self.window_tokens=int(window.get())
            del self.history[self.rounds:]
            self.history_btn.config(text=f'上下文 · {self.rounds} 轮' if self.keep else '上下文 · 关',fg=GREEN if self.keep else FG)
            self.pref.update(mode=mode.get(),base=base,name=name,wake=bool(wake.get()))
            self.secret=key
            self.model_label.config(text=mode.get(),fg=DIM)
            self.set_policy()
            self.jobs.put(('release',0,'',(),False,None,(),self.window_tokens))
            try:
                # Never persist credentials, a private endpoint, or an external routing decision.
                stored={'mode':mode.get() if mode.get()!=CUSTOM else TRANSCRIBE,'wake':bool(wake.get())}
                PREFS.write_text(json.dumps(stored,ensure_ascii=False),encoding='utf8')
            except OSError:pass
            w.done()
            self.hint('设置已应用，按 F9 开启转写。也可输入文字后回车测试模型。')
        r=line(6)
        a.button(r,'应用设置',save,color=GREEN,control=False).pack(side='right')
        a.button(r,'取消',w.done,control=False).pack(side='right',padx=p(10))
        a.label(r,'更换模型后麦克风会关闭',12).pack(side='left')
