"""Desktop controller for the SDS824X HD. All USB transfers run on one worker."""
import ctypes as c
from concurrent.futures import Future
import io
import math
import os
import queue
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
from scope import Scope
import devices
from instrument import validate_target
from speech_panel import Assistant
from scope_actions import Actions
from lab import handle_lab
from lab_view import Lab
from instrument_view import Editor
from wave_data import export

def desktop():
    path = c.create_unicode_buffer(260)
    if c.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, path) == 0:
        return Path(path.value)
    return Path.home() / 'Desktop'

FOLDER = desktop() / '示波器截图'

def save_screen(data, folder=FOLDER):
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime('SDS824X_%Y%m%d_%H%M%S_%f')[:-3]
    for index in range(1000):
        file = folder / (stamp + (f'_{index}' if index else '') + '.png')
        try:
            f = file.open('xb')
        except FileExistsError:
            continue
        try:
            with f:
                f.write(data)
        except Exception:
            file.unlink(missing_ok=True)
            raise
        return file
    raise FileExistsError("无法生成新的截图文件名")

def worker(tasks, events):
    scope = None
    actions=Actions()
    while True:
        op, command = tasks.get()
        token = None
        if op in ('quit','connect') and scope:
            scope.close()
            scope = None
        if op == 'quit':
            return
        try:
            if op == 'voice':
                ticket, title, cmd, token = command
            if scope is None:
                if op!='connect':
                    if token is not None:
                        token.cancel()
                        events.put(('voice_result', (ticket, False, '未连接，指令未执行')))
                    continue
                actions.stack.clear()
                if command and command != devices.DEFAULT:
                    events.put(('identified', devices.identify(command)))
                    continue
                scope = Scope()
                command = ''
                events.put(('connected', scope.identity))
            if op=='voice':
                if not token.set_running_or_notify_cancel():
                    events.put(('voice_result', (ticket, False, '排队指令已取消')))
                    continue
                ok=True
                try:
                    if cmd.startswith('wave '):
                        detail=export(scope,actions,FOLDER,cmd.split()[1])
                    elif cmd.startswith('lab '):
                        detail=handle_lab(scope,actions,cmd,events,FOLDER)
                    elif cmd=='save':
                        image=scope.screen()
                        try:
                            file=save_screen(image)
                            actions.capture(file)
                        except OSError as error:raise ValueError('截图保存失败 '+str(error))
                        events.put(('saved',file))
                        events.put(('image',image))
                        detail='已保存  '+file.name
                    elif cmd=='refresh':
                        events.put(('image',scope.screen()))
                        detail='已刷新屏幕'
                    else:
                        try:detail=actions.perform(scope,title,cmd)
                        except (FileExistsError,FileNotFoundError,PermissionError) as error:raise ValueError('无法移动文件 '+str(error))
                        if cmd=='undo' and '文件夹' in detail:events.put(('moved',None))
                except ValueError as exc:
                    detail=str(exc)
                    ok=False
                events.put(('voice_result',(ticket,ok,detail)))
                events.put(('settings',scope.settings()))
                if cmd not in ('save','refresh') and not cmd.startswith('lab record ') and tasks.empty():
                    events.put(('image',scope.screen()))
                continue
            if command:
                try:
                    if command == ':AUToset':
                        actions.perform(scope, '自动设置', command)
                    else:
                        if command in ('up', 'down'):
                            # A queued step is relative to the latest instrument readback.
                            command = step_command(scope.query(':TIM:SCAL?'), command == 'up')
                        if ' ' in command:
                            validate_target(*command.split(' ', 1))
                        scope.write(command)
                        time.sleep(.12)
                except ValueError as exc:
                    events.put(('rejected', str(exc)))
                    continue
            if op == 'save':
                data = scope.screen()
                try:
                    file = save_screen(data)
                except OSError as exc:
                    events.put(('file_error', str(exc)))
                else:
                    events.put(('saved', file))
                events.put(('image',data))
            else:
                settings=scope.settings()
                events.put(('settings', settings))
                if command and ' ' in command:
                    key,want=command.split(' ',1)
                    if key in settings:
                        actual=settings[key]
                        try:
                            match=math.isclose(float(actual),float(want),rel_tol=.002)
                        except ValueError:
                            match=actual.upper()[:3]==want.upper()[:3]
                        if not match:
                            events.put(('limit',actual))
                if tasks.empty():
                    events.put(('image',scope.screen()))
        except Exception as exc:
            if scope:
                scope.close()
                scope = None
            events.put(('error',str(exc)))
        finally:
            if token is not None:
                if token.running():
                    token.set_result(None)
                events.put(('retired', token))
            events.put(('done',op))

BG = '#0d121a'
PANEL = '#171e29'
FIELD = '#263243'
LINE = '#2b3748'
DIM = '#a1b1c6'
FG = '#f1f5fa'
GREEN = '#52e4bd'
DARK = '#062923'
RED = '#ff898e'
COLORS = ['#f9d65c','#76aaff','#f68491','#8bdf8c']
MODES = {'自动':'AUTO','正常':'NORMal','单次':'SINGle'}
SLOPES = {'上升沿':'RISing','下降沿':'FALLing','交替':'ALTern'}
SOURCES = {f'CH{i}':f'C{i}' for i in range(1,5)}

def steps(low, high):
    return [float(f'{m}e{e}') for e in range(-10,6) for m in (1,2,5) if low <= float(f'{m}e{e}') <= high]

def unit(n, suffix):
    for mult, prefix in [(1,' '),(.001,' m'),(1e-6,' μ'),(1e-9,' n'),(1e-12,' p')]:
        if abs(n) >= mult or n == 0:
            return f'{n/mult:g}{prefix}{suffix}'
    return f'{n:g} {suffix}'

TIME = {unit(n,'s'):f'{n:.4E}' for n in steps(1e-9,100)}
VOLT = {unit(n,'V'):f'{n:.4E}' for n in steps(.0005,100)}
COUPLING = {x:x for x in ('DC','AC','GND')}

def step_command(current, increase):
    value = float(current)
    levels = list(TIME.values())
    for target in levels if increase else reversed(levels):
        if (float(target) - value) * (1 if increase else -1) > value * 1e-6:
            return ':TIM:SCAL ' + target
    raise ValueError('已到时基边界')


def description(key, value, options):
    if key.endswith('SCAL'):
        return unit(float(value), 's' if key == ':TIM:SCAL' else 'V')
    for label, token in options.items():
        if token[:3].upper() == value[:3].upper():
            return label
    return value

class App:
    def __init__(self, root):
        self.root = root
        root.title("示波器上位机  ·  SDS824X HD")
        root.configure(bg=BG)
        icon = Path(__file__).with_name('scope.ico')
        if not icon.exists() and getattr(sys,'frozen',False):
            icon = Path(sys.executable).with_name('scope.ico')
        if icon.exists():
            root.iconbitmap(str(icon))
        width, height = root.winfo_screenwidth(), root.winfo_screenheight()
        self.factor = min(max(1,root.winfo_fpixels('1i')/96), (width-32)/1170, (height-90)/850)
        p = self.p
        root.geometry(f'{p(1170)}x{p(850)}')
        root.minsize(p(1010),p(790))
        root.option_add('*TCombobox*Listbox.font', self.font(13))
        root.option_add('*TCombobox*Listbox.background',FIELD)
        root.option_add('*TCombobox*Listbox.foreground',FG)
        root.option_add('*TCombobox*Listbox.selectBackground','#146c62')
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('Scope.TEntry', padding=p(4), fieldbackground=FIELD, foreground=FG,
                        insertcolor=GREEN, bordercolor=LINE, lightcolor=FIELD, darkcolor=FIELD)
        style.map('Scope.TEntry', fieldbackground=[('disabled', PANEL)],
                  foreground=[('disabled', DIM)], bordercolor=[('focus', GREEN)])
        style.configure('TCombobox',padding=p(5),arrowsize=p(13),bordercolor=LINE,
                        lightcolor=FIELD,darkcolor=FIELD,arrowcolor=DIM,background=FIELD)
        style.map('TCombobox',fieldbackground=[('readonly',FIELD),('disabled',PANEL)],
                  foreground=[('disabled','#7c899a'),('readonly',FG)],
                  selectbackground=[('readonly',FIELD)],selectforeground=[('readonly',FG)],
                  bordercolor=[('focus',GREEN),('active','#63788e')])
        self.tasks, self.events = queue.Queue(), queue.Queue()
        self.thread = threading.Thread(target=worker,args=(self.tasks,self.events),daemon=True)
        self.thread.start()
        self.connection = devices.DEFAULT
        self.pending = []
        self.queued = set()
        root.bind('<F2>', lambda e: self.devices())
        self.controls = []
        self.limit=False
        self.boxes = {}
        self.switches = {}
        self.settings = {}
        self.connected = self.closing = False
        self.image = self.last_file = None
        self.render_id = None
        self.next_refresh = time.monotonic()
        self.auto = tk.BooleanVar(value=True)
        self.build()
        self.online(False)
        root.bind('<F8>',lambda e:self.request('save'))
        root.bind('<F5>',lambda e:self.request('refresh'))
        root.protocol('WM_DELETE_WINDOW',self.close)
        self.request('connect')
        self.pump()

    def p(self,n):
        return max(1,round(n*self.factor))

    def font(self,size,bold=False):
        return ('Microsoft YaHei UI',-self.p(size),'bold' if bold else 'normal')

    def frame(self,parent,bg=PANEL,**opts):
        return tk.Frame(parent,bg=bg,**opts)

    def label(self,parent,text,size=13,color=DIM,bold=False,**opts):
        return tk.Label(parent,text=text,bg=parent['bg'],fg=color,font=self.font(size,bold),
                        bd=0,**opts)

    def button(self,parent,text,call,bg=FIELD,color=FG,size=13,control=True,**opts):
        b=tk.Button(parent,text=text,command=call,relief='flat',bd=0,highlightthickness=0,
                    font=self.font(size,True),bg=bg,fg=color,cursor='hand2',disabledforeground='#778699',
                    activebackground='#7ef1d4' if bg==GREEN else '#39495f',
                    activeforeground=color,padx=self.p(8),pady=self.p(6),**opts)
        def hover(enter):
            if b['state'] != 'disabled':
                b.configure(bg=('#78f3d1' if bg==GREEN else '#354358') if enter else b.base)
        b.base=bg
        b.bind('<Enter>',lambda e:hover(True))
        b.bind('<Leave>',lambda e:hover(False))
        if control:
            self.controls.append(b)
        return b

    def combo(self,parent,key,choices):
        b=ttk.Combobox(parent,width=4,values=list(choices),state='readonly',
                       font=self.font(13),height=14,takefocus=True)
        b.bind('<<ComboboxSelected>>',lambda e:self.change(key,b,choices))
        b.bind('<MouseWheel>',lambda e:'break')
        self.boxes[key]=(b,choices)
        return b

    def build(self):
        p=self.p
        header=self.frame(self.root,BG)
        header.pack(fill='x',padx=p(22),pady=(p(16),p(14)))
        logo=tk.Canvas(header,width=p(38),height=p(38),bg=GREEN,highlightthickness=0)
        logo.pack(side='left',padx=(0,p(12)))
        logo.create_line(*[p(n) for n in (4,21,11,21,15,9,21,30,25,16,29,21,34,21)],
                         fill=DARK,width=p(3),joinstyle='round')
        self.label(header,'示波器控制台',21,FG,True).pack(side='left')
        self.button(header, '设备  F2', self.devices, control=False).pack(side='left',padx=p(8))
        self.link=self.button(header,'重新连接',lambda:self.request('connect'),control=False)
        self.link.pack(side='right')
        self.status=self.label(header,'正在连接 USB…',13,GREEN,True)
        self.status.pack(side='right',padx=p(15))

        body=self.frame(self.root,BG)
        body.pack(fill='both',expand=True,padx=p(20),pady=(0,p(18)))
        right=self.frame(body,width=p(332))
        right.pack(side='right',fill='y',padx=(p(15),0))
        right.pack_propagate(False)
        left=self.frame(body,BG)
        left.pack(side='left',fill='both',expand=True)
        bar=self.frame(left)
        bar.pack(side='bottom',fill='x',pady=(p(14),0))
        row=self.frame(bar)
        row.pack(fill='x',padx=p(15),pady=(p(13),p(9)))
        self.snap=self.button(row,'一键截图保存    F8',lambda:self.request('save'),GREEN,DARK,16)
        self.snap.pack(side='left',fill='x',expand=True,ipady=p(3))
        self.button(row,'实验记录  F7',lambda:self.lab.ask('record'),color=GREEN).pack(side='left',padx=(p(10),0),fill='y',ipadx=p(7))
        self.button(row,'打开截图文件夹',self.folder,control=False).pack(side='left',padx=(p(10),0),fill='y',ipadx=p(10))
        self.last=self.label(bar,'保存到  桌面 / 示波器截图',13)
        self.last.pack(side='left',padx=p(16),pady=(0,p(12)))
        self.last.bind('<Button-1>',self.open_last)
        self.note=self.label(bar,'',12,GREEN)
        self.note.pack(side='right',padx=p(15),pady=(0,p(12)))
        self.assistant=Assistant(self,header,left)
        pane=self.frame(left)
        pane.pack(fill='both',expand=True)
        top=self.frame(pane)
        top.pack(fill='x',padx=p(15),pady=p(11))
        self.label(top,'仪器屏幕',15,FG,True).pack(side='left')
        self.stamp=self.label(top,'',12)
        self.stamp.pack(side='left',padx=p(10))
        self.button(top,'刷新  F5',lambda:self.request('refresh'),size=12).pack(side='right')
        tk.Checkbutton(top,text='自动刷新',variable=self.auto,font=self.font(13),fg=DIM,
                       bg=PANEL,selectcolor=FIELD,activeforeground=FG,activebackground=PANEL,
                       cursor='hand2',bd=0,highlightthickness=0).pack(side='right',padx=p(12))
        self.button(top,'分析  F6',lambda:self.lab.ask('survey'),size=12,color=GREEN).pack(side='right',padx=p(5))
        self.button(top,'实验助手  F4',lambda:self.lab.open(),size=12,control=False).pack(side='right',padx=p(3))
        self.button(top,'完整控制  F3',lambda:self.editor.open(),size=12,color=GREEN,control=False).pack(side='right',padx=p(3))
        self.canvas=tk.Canvas(pane,bg='#06090e',highlightthickness=0,width=1,height=1)
        self.canvas.pack(fill='both',expand=True,padx=p(12),pady=(0,p(12)))
        self.canvas.bind('<Configure>',self.resize)
        self.empty='正在读取示波器屏幕…'
        self.build_controls(right)
        self.lab=Lab(self,right,FOLDER)
        self.editor=Editor(self)

    def devices(self):
        devices.show(self)

    def build_controls(self,right):
        p=self.p
        def row(gap=9):
            f=self.frame(right)
            f.pack(fill='x',padx=p(16),pady=(p(gap),0))
            return f
        def title(text):
            self.frame(right,LINE,height=1).pack(fill='x',pady=(p(15),0),padx=p(16))
            r=row(12)
            self.label(r,text,15,FG,True).pack(side='left')
            return r
        def cells(f,widgets,weights):
            for i,(w,wgt) in enumerate(zip(widgets,weights)):
                f.columnconfigure(i,weight=wgt,uniform='cols')
                w.grid(row=0,column=i,sticky='nsew',padx=(p(6) if i else 0,0))
        f=row(15)
        self.label(f,'采集控制',15,FG,True).pack(side='left')
        self.state=self.label(f,'—',13,GREEN)
        self.state.pack(side='right')
        f=row(11)
        cells(f,[self.button(f,txt,lambda cmd=cmd:self.request('set',cmd),color=col)
                 for txt,cmd,col in [('运行',':TRIG:RUN',GREEN),('停止',':TRIG:STOP',RED),
                                     ('单次',':TRIG:MODE SINGle',FG),('自动设置',':AUToset',FG)]],[10,10,10,15])
        r=title('水平时基')
        self.label(r,'时间 / 格',12).pack(side='right')
        f=row()
        cells(f,[self.button(f,'−',lambda:self.step(-1)),self.combo(f,':TIM:SCAL',TIME),
                 self.button(f,'＋',lambda:self.step(1))],[1,4,1])
        r=title('模拟通道')
        self.label(r,'点击通道开关',12).pack(side='right')
        f=row(7)
        cells(f,[self.label(f,t,12) for t in ['通道','电压 / 格','耦合']],[10,15,10])
        for i in range(1,5):
            f=row(7)
            prefix=f':CHAN{i}:'
            switch=self.button(f,f'CH{i}',lambda k=prefix+'SWIT':self.toggle(k),color=COLORS[i-1],size=12)
            self.switches[prefix+'SWIT']=(switch,COLORS[i-1])
            cells(f,[switch,self.combo(f,prefix+'SCAL',VOLT),self.combo(f,prefix+'COUP',COUPLING)],[10,15,10])
        r=title('触发')
        self.kind=self.label(r,'',12)
        self.kind.pack(side='right')
        f=row(8)
        cells(f,[self.label(f,t,12) for t in ['模式','信源','斜率']],[10,9,12])
        f=row(6)
        cells(f,[self.combo(f,':TRIG:MODE',MODES),self.combo(f,':TRIG:EDGE:SOUR',SOURCES),
                 self.combo(f,':TRIG:EDGE:SLOP',SLOPES)],[10,9,12])
        f=row(10)
        self.level=tk.Entry(f,width=6,font=self.font(14),bg=FIELD,fg=FG,insertbackground=FG,
                            relief='flat',justify='center',disabledbackground=PANEL,disabledforeground=DIM)
        self.level.bind('<Return>',self.apply_level)
        self.level.bind('<Escape>',lambda e:self.root.focus_set())
        self.apply=self.button(f,'应用',self.apply_level)
        cells(f,[self.label(f,'电平 (V)'),self.level,self.apply],[10,13,8])

    def online(self,yes):
        self.connected=yes
        for b in self.controls:
            b.configure(state='normal' if yes else 'disabled')
        for key,(b,_) in self.boxes.items():
            enabled=yes and key in self.settings
            if key.startswith(':CHAN'):
                enabled=enabled and self.settings.get(key[:7]+'SWIT','OFF').upper() in ('ON','1')
            b.configure(state='readonly' if enabled else 'disabled')
        ok=yes and ':TRIG:EDGE:LEV' in self.settings
        for b in [self.level,self.apply]:
            b.configure(state='normal' if ok else 'disabled')

    def update_controls(self,data):
        self.settings=data
        self.online(True)
        if 'save' in self.pending:
            self.snap.configure(state='disabled')
        for key,(b,options) in self.boxes.items():
            if self.root.tk.call('winfo','ismapped',self.root.tk.call('ttk::combobox::PopdownWindow',b)):
                continue
            b.set(description(key,data[key],options) if key in data else '—')
        for key,(b,color) in self.switches.items():
            on=data[key].upper() in ('ON','1')
            b.base=color if on else FIELD
            b.configure(bg=b.base,fg=BG if on else color,text='CH'+key[5] + ('  开' if on else '  关'))
        state=data[':TRIG:STAT']
        name={'stop':'已停止','arm':'等待触发','ready':'就绪','auto':'自动采集',"trig'd":'已触发'}.get(state.lower(),state)
        self.state.config(text=name,fg=RED if state.lower()=='stop' else GREEN)
        edge=':TRIG:EDGE:LEV' in data
        self.kind.config(text='边沿触发' if edge else data[':TRIG:TYPE'])
        if str(self.root.tk.call('focus'))!=str(self.level):
            self.level.configure(state='normal')
            self.level.delete(0,'end')
            self.level.insert(0,f"{float(data[':TRIG:EDGE:LEV']):g}" if edge else '—')
            if not edge:
                self.level.configure(state='disabled')

    def change(self,key,b,choices):
        value=choices.get(b.get())
        self.root.focus_set()
        if value:
            self.request('set',f'{key} {value}')

    def toggle(self,key):
        if key in self.settings:
            self.request('set',key+(' OFF' if self.settings[key].upper() in ('ON','1') else ' ON'))

    def step(self,direction):
        if ':TIM:SCAL' in self.settings:
            self.request('set', 'up' if direction == 1 else 'down')

    def apply_level(self,event=None):
        try:
            v=float(self.level.get())
            if not math.isfinite(v):
                raise ValueError
        except ValueError:
            messagebox.showwarning('触发电平','请输入以伏特为单位的数值。')
            return
        self.root.focus_set()
        self.request('set',f':TRIG:EDGE:LEV {v:.6E}')

    def folder(self):
        try:
            FOLDER.mkdir(exist_ok=True,parents=True)
            os.startfile(FOLDER)
        except OSError as exc:
            messagebox.showerror("无法打开文件夹",str(exc))

    def open_last(self,event):
        if self.last_file:
            try:
                os.startfile(self.last_file)
            except OSError:
                self.folder()

    def cancel_queued(self):
        jobs = self.queued
        cancelled = sum(token.cancel() for token in jobs if not token.done())
        return cancelled, any(token.running() for token in jobs)

    def request(self,op,command=''):
        if self.closing or (op!='connect' and not self.connected):
            return
        if op in self.pending and op not in ('voice','set'):
            return
        if op == 'voice':
            token = Future()
            self.queued.add(token)
            command = (*command, token)
        if op=='save':
            self.snap.configure(text='正在读取原屏…',state='disabled',disabledforeground=DARK)
        elif op=='connect':
            self.assistant.invalidate()
            self.online(False)
            self.lab.reset()
            self.image = None
            self.empty = '正在识别设备…'
            self.resize()
            command = self.connection
            self.status.config(text='正在识别设备…',fg=DIM)
            self.link.configure(state='disabled')
        elif op=='set':
            if command == ':AUToset' and not messagebox.askokcancel(
                    '自动设置', '将改变多个仪器参数并清空撤回记录，是否继续？', parent=self.root):
                return
            self.limit=False
            self.note.config(text='正在设置…',fg=GREEN)
        self.pending.append(op)
        self.tasks.put((op,command))

    def resize(self,event=None):
        if self.render_id:
            self.root.after_cancel(self.render_id)
        self.render_id=self.root.after(50,self.render)

    def render(self):
        self.render_id=None
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        self.canvas.delete('all')
        if self.image:
            scale=min(w/self.image.width,h/self.image.height)
            img=self.image.resize((max(1,round(self.image.width*scale)),max(1,round(self.image.height*scale))),Image.Resampling.LANCZOS)
            self.photo=ImageTk.PhotoImage(img)
            self.canvas.create_image(w/2,h/2,image=self.photo)
        else:
            self.canvas.create_text(w/2,h/2,text=self.empty,fill=DIM,width=w*.8,justify='center',font=self.font(15))

    def handle(self,kind,data):
        if kind=='connected':
            self.lab.reset()
            self.online(True)
            self.status.config(text='●  USB 已连接    SDS824X HD',fg=GREEN)
        elif kind == 'identified':
            self.online(False)
            self.status.config(text='●  仅识别 · 已断开',fg=GREEN)
            self.empty = f'{data}\n{self.connection.transport}\n\n识别成功，未启用控制。按 F2 切换或恢复默认设备。'
            self.resize()
        elif kind=='settings':
            self.update_controls(data)
        elif kind=='image':
            self.image=Image.open(io.BytesIO(data))
            self.image.load()
            self.stamp.config(text=''+time.strftime('%H:%M:%S'))
            self.resize()
        elif kind=='reading':
            self.lab.display(*data)
        elif kind=='spoken':
            self.lab.spoken(*data)
        elif kind=='voice_result':
            ticket,ok,msg=data
            if ticket[-1].startswith('lab '):
                msg=self.lab.finish(ticket[-1],ok,msg)
            self.editor.report(ok,msg)
            self.assistant.finished(ticket,ok,msg)
        elif kind=='moved':
            if self.last_file and not self.last_file.exists():
                self.last_file=None
                self.last.config(text='上次截图已撤回',fg=DIM,cursor='')
        elif kind=='saved':
            self.last_file=data
            self.last.config(text='已保存  '+(data.parent.name+'  ·  屏幕.png' if data.name=='屏幕.png' else data.name),fg=GREEN,cursor='hand2')
            self.note.config(text='点击文件名查看',fg=DIM)
        elif kind == 'retired':
            self.queued.discard(data)
        elif kind == 'rejected':
            self.limit = True
            self.note.config(text=data, fg=RED)
        elif kind=='limit':
            self.limit=True
            self.note.config(text='设置受限，已显示实际值',fg=RED)
        elif kind=='file_error':
            messagebox.showerror("截图保存失败",data)
        elif kind=='error':
            if self.assistant.mic:self.assistant.stop()
            self.assistant.invalidate()
            self.assistant.busy=False
            self.assistant.hint('连接失败或中断，请按 F2 核对设备。',RED)
            self.lab.reset()
            self.editor.report(False,'连接失败或中断，请重新连接')
            self.online(False)
            self.image=None
            self.empty='连接失败，请按 F2 检查设备与通信层。\n\n'+data
            self.resize()
            self.status.config(text='●  未连接',fg=RED)
            self.state.config(text='—')
            self.note.config(text='操作失败，请重新连接',fg=RED)
            self.stamp.config(text='')
        elif kind=='done':
            self.pending.remove(data)
            self.next_refresh=time.monotonic()+3
            if data=='connect':
                self.link.configure(state='normal')
                if self.connected:
                    self.note.config(text='')
            if data=='save':
                self.snap.configure(text='一键截图保存    F8',state='normal' if self.connected else 'disabled')
            if data=='set' and self.connected and 'set' not in self.pending and not self.limit:
                self.note.config(text='已读取仪器当前设置',fg=DIM)

    def pump(self):
        while not self.events.empty():
            kind,data=self.events.get_nowait()
            try:
                self.handle(kind,data)
            except Exception as exc:
                self.handle('error',str(exc))
        if self.closing and not self.pending:
            self.tasks.put(('quit',''))
            self.thread.join(timeout=1)
            self.root.destroy()
            return
        if (self.connected and not self.pending and self.auto.get() and
            self.root.state()!='iconic' and time.monotonic()>=self.next_refresh):
            self.request('refresh')
        self.root.after(75,self.pump)

    def close(self):
        if self.closing:return
        self.closing=True
        self.cancel_queued()
        self.root.withdraw()
        self.assistant.close()

def main():
    if sys.argv[1:] == ['--self-test']:
        from self_check import check
        check()
        return
    c.windll.user32.SetProcessDPIAware()
    c.windll.kernel32.CreateMutexW.restype=c.c_void_p
    mutex=c.windll.kernel32.CreateMutexW(None,False,'Local\\SDS824XHD_ScopeDesk')
    if c.windll.kernel32.GetLastError()==183:
        hwnd=c.windll.user32.FindWindowW(None,'示波器上位机  ·  SDS824X HD')
        if hwnd:
            c.windll.user32.ShowWindow(hwnd,9)
            c.windll.user32.SetForegroundWindow(hwnd)
        return
    root=tk.Tk()
    App(root)
    root.mainloop()

if __name__=='__main__':
    main()
