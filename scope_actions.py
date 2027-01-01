"""All hardware reads and writes run serially on the existing USB worker."""
import math,re,time
from collections import deque

def same(a,b):
    try:return math.isclose(float(a),float(b),rel_tol=.00001,abs_tol=1e-14)
    except ValueError:return a.upper()[:3]==b.upper()[:3]

class Actions:
    def __init__(self):
        self.stack=deque(maxlen=16)

    def snapshot(self,s,key):
        if key=='run':
            return 'STOP' if s.query(':TRIG:STAT?').upper()=='STOP' else 'RUN'
        return s.query(key+'?')

    def check(self,s,key):
        if key.startswith(':TRIG:EDGE') and s.query(':TRIG:TYPE?').upper()!='EDGE':
            raise ValueError('当前不是边沿触发，请先在面板选择边沿触发')
        if key.startswith(':CHAN') and not key.endswith(':SWIT'):
            src=key.split(':')[1]
            if s.query(':'+src+':SWIT?').upper() not in ('ON','1'):
                raise ValueError('请先打开 CH'+src[-1])
    def write(self,s,key,target):
        s.write(':TRIG:'+target if key=='run' else key+' '+target)
        time.sleep(.15)
        actual=self.snapshot(s,key)
        if not same(actual,target):
            time.sleep(.2)
            actual=self.snapshot(s,key)
        return actual
    def capture(self,path):
        st=path.stat()
        self.stack.append(('截图','file',path,(st.st_size,st.st_mtime_ns),()))
    def guard(self,s,key):
        fields=[]
        if key==':TRIG:EDGE:LEV':fields=[':TRIG:EDGE:SOUR']
        if key.endswith(':OFFS') or key.endswith(':SCAL') and key.startswith(':CHAN'):
            fields=[key.rsplit(':',1)[0]+':PROB']
        return tuple(s.query(k+'?') for k in fields)
    def undo(self,s):
        if not self.stack:raise ValueError('本次连接中没有可撤回的操作')
        title,key,before,after,guard=self.stack[-1]
        if key.startswith('pro '):
            from instrument import restore
            return restore(s,self.stack)
        if key=='record':
            from lab import undo_record
            return undo_record(self.stack)
        if key=='file':
            if not before.exists():raise ValueError('截图已移走，未修改其他文件')
            stat=before.stat()
            if (stat.st_size,stat.st_mtime_ns)!=after:raise ValueError('截图已被修改，未移动')
            dest=before.parent/'已撤回'/before.name
            dest.parent.mkdir(exist_ok=True)
            if dest.exists():raise ValueError('已撤回文件夹存在同名文件')
            before.rename(dest)
            self.stack.pop()
            return '截图已移到「已撤回」文件夹'
        self.check(s,key)
        if self.guard(s,key)!=guard or not same(self.snapshot(s,key),after):
            raise ValueError('仪器参数后来有变动，未覆盖当前值')
        actual=self.write(s,key,before)
        if not same(actual,before):raise ValueError('恢复值与原值不符，请检查仪器面板')
        self.stack.pop()
        return '已撤回  '+title+'  ·  已恢复 '+before

    def perform(self,s,title,cmd):
        if cmd=='undo':return self.undo(s)
        if cmd.startswith('pro '):
            from instrument import perform
            return perform(s,self,cmd)
        if cmd.startswith('read '):
            key=cmd.split()[1]
            self.check(s,key)
            return title+'  '+f'{float(self.snapshot(s,key)):.7g}'
        if cmd.startswith('measure '):
            _,what,channel=cmd.split()
            src=s.query(':MEAS:SIMP:SOUR?').strip().upper()
            if channel not in ('0','1','2','3','4'):raise ValueError('无效通道')
            if channel!='0' and src!='C'+channel:
                if s.query(':CHAN'+channel+':SWIT?')!='ON':raise ValueError('请先打开 CH'+channel)
                if not re.fullmatch('C[1-4]',src) or not s.query(':MEAS:MODE?').upper().startswith('SIMP'):
                    raise ValueError('请先选用模拟通道简单测量')
                try:
                    s.write(':MEAS:SIMP:SOUR C'+channel)
                    time.sleep(.55)
                    if s.query(':MEAS:SIMP:SOUR?')!='C'+channel:raise ValueError('无法切换测量源')
                    return self.perform(s,title,'measure '+what+' 0')
                finally:s.write(':MEAS:SIMP:SOUR '+src)
            from instrument import MEAS
            if what not in MEAS:raise ValueError('该测量项目不支持')
            if not s.query(':MEAS:MODE?').upper().startswith('SIMP'):
                raise ValueError('请在示波器选择简单测量模式，已保留高级测量设置')
            raw=s.query(':MEAS:SIMP:VAL? '+what)
            empty='number of measurements is zero' in raw.lower()
            hidden=s.query(':MEAS?').upper()=='OFF'
            def numeric(text):
                try:return math.isfinite(float(text)) and abs(float(text))<1e30
                except ValueError:return False
            try:
                if hidden:s.write(':MEAS ON')
                if empty:s.write(':MEAS:SIMP:ITEM '+what+',ON')
                if empty or hidden or not numeric(raw):
                    for n in range(4):
                        time.sleep(.5 if not n else .25)
                        raw=s.query(':MEAS:SIMP:VAL? '+what)
                        if numeric(raw):break
            finally:
                try:
                    if empty:s.write(':MEAS:SIMP:ITEM '+what+',OFF')
                finally:
                    if hidden:s.write(':MEAS OFF')
            if not numeric(raw) and what in ('FREQ','PER'):
                from lab import scan
                reading=scan(s)
                if reading.values[what] is not None:return reading.channel+' '+reading.label(what)+(' · 触发计频' if reading.counter else '')
            if not numeric(raw):raise ValueError('无有效测量结果，请检查测量源与波形')
            return src+'  '+title+'  '+f'{float(raw):.7g}'
        if cmd==':AUToset':
            s.write(cmd)
            self.stack.clear()
            time.sleep(1.6)
            s.query(':TRIG:STAT?')
            return '已发送自动设置，不能撤回整机设置'
        if cmd in ('up','down'):
            value=float(self.snapshot(s,':TIM:SCAL'))
            vals=[float(f'{m}e{e}') for e in range(-9,3) for m in (1,2,5) if float(f'{m}e{e}')<=100]
            choice=next((x for x in (vals if cmd=='up' else reversed(vals)) if (x>value*1.00001 if cmd=='up' else x<value*.99999)),None)
            if choice is None:raise ValueError('已到时基边界')
            cmd=':TIM:SCAL '+f'{choice:.8E}'
        if cmd in (':TRIG:RUN',':TRIG:STOP'):
            key,target='run',cmd.split(':')[-1]
        else:
            key,target=cmd.split(' ',1)
            if not re.fullmatch(r':(?:CHAN[1-4]:(?:SCAL|OFFS|SWIT|INV|BWL|COUP)|TIM:(?:SCAL|DEL)|TRIG:(?:MODE|EDGE:(?:LEV|SOUR|SLOP)))',key):
                raise ValueError('未支持的硬件参数')
            if not re.fullmatch(r'(?:ON|OFF|FULL|20M|AC|DC|GND|C[1-4]|RISing|FALLing|ALTern|SINGle|NORMal|AUTO|[-+]?\d+\.?\d*(?:E[+-]?\d+)?)',target):
                raise ValueError('非法参数')
            from instrument import validate_target
            validate_target(key, target)
        self.check(s,key)
        before=self.snapshot(s,key)
        guard=self.guard(s,key)
        actual=self.write(s,key,target)
        if not same(before,actual):
            self.stack.append((title,key,before,actual,guard))
        if not same(actual,target):
            if title=='触发居中' and abs(float(actual)-float(target))<=float(s.query(':CHAN'+guard[0][-1]+':SCAL?'))*.015:
                return '已按仪器分辨率居中  '+actual+' V'
            raise ValueError('仪器回读为 '+actual+'，与目标不同，请检查量程或分辨率')
        if target=='SINGle':return '已设单次采集，仅能恢复触发模式，无法找回旧波形'
        return '已执行  '+title