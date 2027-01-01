"""SDS824X HD measurement, framing and notebook actions. Runs on the USB worker only."""
import csv
import math
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from terms import Setting

FIELDS = {
    'FREQ':('频率','Hz'), 'PER':('周期','s'), 'PKPK':('峰峰值','V'),
    'RMS':('有效值','V'), 'MAX':('最大值','V'), 'MIN':('最小值','V')}
SCALES = [float(f'{m}e{e}') for e in range(-9,3) for m in (1,2,5) if float(f'{m}e{e}')<=100]
NAMES = {'survey':'分析波形','record':'记录实验','compare':'对比上次','speak':'播报读数',
         'middle':'触发电平居中','cycles':'调整显示周期'}
def parse_lab(text):
    """Only complete requests get shortcuts. Never extract a command from a conversation."""
    t=text.strip('，,。！! ')
    t=re.sub(r'^(?:请你|麻烦你|麻烦|请|帮我|给我|帮忙|现在|把|将|来|一下|[,，])+','',t)
    t=re.sub(r'(?:一下|吧|谢谢|了|啦|[。!,])+$', '',t)
    ch='0'
    match=re.search(r'(?:通道|CH|C)([一二三四1234])|第?([一二三四1234])(?:号|个)?(?:通道|路)',t,re.I)
    if match:
        ch=(match[1] or match[2]).translate(str.maketrans('一二三四','1234'))
        t=t[:match.start()]+t[match.end():].removeprefix('的')
        t=t.replace('的波形','波形').replace('的信号','信号').replace('的读数','读数')
    if ch!='0' and t in ('记录','保存','记录一下'):t='记录实验'
    if ch!='0' and t in ('分析','测量','看看','分析一下'):t='分析波形'
    suffix='' if ch=='0' else ' CH'+ch
    def action(key,arg=0):
        label=NAMES[key] if key!='cycles' else f'显示约 {arg} 个周期'
        return Setting(label+suffix,f'lab {key} {ch} {arg}')
    if re.fullmatch(r'(?:分析|看看|看一下|检测|测量|检查|诊断|测一测|分析一下|检查一下)(?:当前|这个|一下)?(?:波形|信号|主要参数|全部参数|各项参数)|波形(?:分析|体检|诊断)|信号体检|一键测量|综合测量|测一下波形',t):
        return action('survey')
    if re.fullmatch(r'(?:记录|保存|记下|记|存下|存)(?:当前|这|这一|一|本)?(?:组|次|份)?(?:实验记录|实验数据|实验结果|测量结果|读数|实验|测量数据|波形和数据|截图和数据)|(?:记录|记|保存|存)(?:这|这一|一)组|做个实验记录',t):
        return action('record')
    if re.fullmatch(r'(?:对比|比较)(?:一下)?(?:上次|上一组|上一次)(?:读数|数据|测量|结果)?|和上次(?:对比|比较)|对比读数',t):
        return action('compare')
    if re.fullmatch(r'(?:播报|读出|朗读|念一下|报一下|读一下|语音播报|播放一下)(?:当前|一下)?(?:读数|数据|测量结果|波形参数|频率和峰峰值|测量值)|读给我听',t):
        return action('speak')
    if re.fullmatch(r'(?:自动|智能)?(?:触发电平|触发)(?:设为|调到|设置为|调至|放在)?(?:中点|中间|居中|百分之五十|50%)|(?:居中|自动设置)触发电平',t):
        return action('middle')
    m=re.fullmatch(r'(?:让|调到|调整到|设置成|设成|调成|显示|看|放下|屏幕显示|屏幕上显示|波形显示|时基调到|时基调成|横向显示|一屏显示)(?:大概|大约|约)?([一二两三四五六七八九十1-9]|10)个?(?:完整的|完整)?周期(?:的波形)?',t)
    if m:
        x=m[1].replace('两','二')
        return action('cycles',int(x) if x.isdigit() else '零一二三四五六七八九十'.index(x))
    return None

def fmt(v,unit):
    if v is None:return '—'
    for magnitude,prefix in ((1e9,'G'),(1e6,'M'),(1e3,'k'),(1,''),(.001,'m'),(1e-6,'μ'),(1e-9,'n'),(1e-12,'p')):
        if (v==0 and magnitude==1) or (abs(v)>=magnitude and abs(v)>0):
            return f'{v/magnitude:.5g} {prefix}{unit}'
    return f'{v:.3g} {unit}'

def numeric(value,key):
    try:v=float(value)
    except (TypeError,ValueError):return None
    if not math.isfinite(v) or abs(v)>=1e25:return None
    if key in ('PER','FREQ') and v<=0:return None
    if key in ('PKPK','RMS') and v<0:return None
    return v

def delta(new,old):
    if new is None or old is None or abs(old)<1e-12:return '—'
    return f'{(new-old)*100/abs(old):+.2f}%'

@dataclass
class Reading:
    channel: str
    values: dict
    settings: dict
    stamp: datetime
    counter: bool=False
    def label(self,key):
        return fmt(self.values[key],FIELDS[key][1])
    def summary(self):
        return f'{self.channel}   '+ '   ·   '.join(FIELDS[k][0]+' '+self.label(k) for k in ('FREQ','PKPK','RMS'))+('  ·  触发计频' if self.counter else '')
    def comparison(self,old):
        if not old or old.channel!=self.channel:return '已取得第一组读数。下次测量时可对比同一通道。'
        return '与 '+old.stamp.strftime('%H:%M:%S')+' 相比    '+'    '.join(
            FIELDS[k][0]+' '+delta(self.values[k],old.values[k]) for k in ('FREQ','PKPK','RMS'))
    def speech(self):
        words=['通道'+self.channel[-1]]
        for key in ('FREQ','PKPK','RMS'):
            if self.values[key] is None:continue
            label=self.label(key)
            for old,new in [('GHz','吉赫兹'),('MHz','兆赫兹'),('kHz','千赫兹'),('Hz','赫兹'),
                            ('mV','毫伏'),('μV','微伏'),('nV','纳伏'),('V','伏')]:
                label=label.replace(old,new)
            words.append(FIELDS[key][0]+label)
        if len(words)==1:words.append('没有有效读数')
        return '，'.join(words)+'。'
    def span(self):
        pp=self.values['PKPK']
        return pp/float(self.settings[':CHAN'+self.channel[-1]+':SCAL']) if pp is not None else None
    def period(self):
        freq,period=self.values['FREQ'],self.values['PER']
        if not freq or not period or abs(freq*period-1)>.05:
            raise ValueError('频率和周期无法相互验证，请先稳定触发或调整时基')
        return period
    def recommend(self):
        span=self.span()
        if span is None:return '峰峰值不可用，请检查测量源、探头和信号。'
        if span<.5:return '波形高度不足半格。可减小每格电压，检查探头倍率。'
        if span>7.6:return '波形接近满屏。可增大每格电压，检查是否超出屏幕。'
        try:n=10*float(self.settings[':TIM:SCAL'])/self.period()
        except ValueError:return '未获得一致的频率和周期。非周期信号或触发不稳时可能出现这种情况。'
        what='可说“显示三个周期”调整时基。' if n<1.5 or n>8 else '适合查看波形细节。'
        if self.counter:return f'触发计频，周期由频率换算。屏宽约 {n:.3g} 周期。'
        return f'屏宽约 {n:.3g} 个周期，波形高约 {span:.2f} 格。'+what
    def framing(self,count):
        if not 1<=count<=10:raise ValueError('请指定 1 至 10 个周期')
        p=self.period()
        if (self.span() or 0)<.4:raise ValueError('信号幅度太小，未改变时基')
        # The SDS824X HD normal display is ten horizontal divisions.
        target=count*p/10
        if not SCALES[0]<=target<=SCALES[-1]:raise ValueError('目标时基超出支持范围')
        scale=min(SCALES,key=lambda s:abs(math.log(s/target)))
        return scale,scale*10/p
    def midpoint(self):
        v=self.values
        low,high,pp=v['MIN'],v['MAX'],v['PKPK']
        span=self.span()
        if None in (low,high,pp,span) or not .5<=span<=7.6 or high<=low or abs(high-low-pp)>.1*pp:
            raise ValueError('幅度太小、接近满屏或测量不一致，未改变触发电平')
        if self.settings.get(':TRIG:EDGE:SOUR','').upper()!='C'+self.channel[-1]:
            raise ValueError('请使用当前边沿触发源进行触发居中')
        step=float(self.settings[':CHAN'+self.channel[-1]+':SCAL'])*.01
        return round((low+high)/2/step)*step

def scan(scope,requested='0'):
    st=scope.settings()
    if not scope.query(':MEAS:MODE?').upper().startswith('SIMP'):
        raise ValueError('请切换到简单测量模式。已保留仪器上的高级测量设置。')
    prior=scope.query(':MEAS:SIMP:SOUR?').strip().upper()
    if not re.fullmatch(r'C[1-4]',prior):raise ValueError('请先选择一个模拟通道作为测量源')
    source=prior if requested=='0' else 'C'+requested
    if not re.fullmatch('C[1-4]',source) or st[':CHAN'+source[1]+':SWIT'].upper() not in ('ON','1'):
        raise ValueError('请先打开要测量的通道 CH'+source[-1])
    hidden=scope.query(':MEAS?').upper()=='OFF'
    empty='number of measurements is zero' in scope.query(':MEAS:SIMP:VAL? PKPK').lower()
    values={}
    try:
        if source!=prior:scope.write(':MEAS:SIMP:SOUR '+source)
        if hidden:scope.write(':MEAS ON')
        if empty:scope.write(':MEAS:SIMP:ITEM PKPK,ON')
        if hidden or empty or source!=prior:time.sleep(.53)
        if scope.query(':MEAS:SIMP:SOUR?').upper()!=source:raise ValueError('无法切换到指定测量源')
        for attempt in range(3):
            values={key:numeric(scope.query(':MEAS:SIMP:VAL? '+key),key) for key in FIELDS}
            if all(x is not None for x in values.values()):break
            if attempt<2:time.sleep(.22)
        if not any(v is not None for v in values.values()):raise ValueError('没有有效读数，请检查探头和测量源')
        if scope.query(':MEAS:SIMP:SOUR?').upper()!=source:raise ValueError('测量过程中信源发生变化，请重试')
    finally:
        try:
            if empty:scope.write(':MEAS:SIMP:ITEM PKPK,OFF')
        finally:
            try:
                if hidden:scope.write(':MEAS OFF')
            finally:
                if prior!=source:scope.write(':MEAS:SIMP:SOUR '+prior)
    via_counter=False
    # A short screen may contain less than one period. Do not pair a live counter with a stopped trace.
    if (not values['FREQ'] or not values['PER']) and st.get(':TRIG:EDGE:SOUR','').upper()==source and st[':TRIG:STAT'].lower()!='stop':
        a=numeric(scope.query(':TRIG:FREQ?'),'FREQ')
        time.sleep(.18)
        b=numeric(scope.query(':TRIG:FREQ?'),'FREQ')
        if (a and b and math.isclose(a,b,rel_tol=.015) and
            (not values['FREQ'] or math.isclose(b,values['FREQ'],rel_tol=.03)) and
            (not values['PER'] or math.isclose(1/b,values['PER'],rel_tol=.03)) and
            scope.query(':TRIG:STAT?').lower()!='stop' and scope.query(':TRIG:TYPE?').upper()=='EDGE' and
            scope.query(':TRIG:EDGE:SOUR?').upper()==source):
            values.update(FREQ=b,PER=1/b)
            via_counter=True
    return Reading('CH'+source[1],values,st,datetime.now(),via_counter)

def save_record(folder,reading,png):
    import tempfile
    from pathlib import Path
    root=folder/'实验记录'
    root.mkdir(parents=True,exist_ok=True)
    r=reading
    date=r.stamp.strftime('%Y%m%d_%H%M%S_%f')[:-3]
    target=root/(date+'_'+r.channel)
    if target.exists():raise FileExistsError('该记录已存在，请重试')
    st=r.settings
    pre=':CHAN'+r.channel[-1]+':'
    with tempfile.TemporaryDirectory(dir=root,prefix='writing-') as tmp:
        stage=Path(tmp)/'record'
        stage.mkdir()
        (stage/'屏幕.png').write_bytes(png)
        with (stage/'测量.csv').open('x',encoding='utf-8-sig',newline='') as out:
            w=csv.writer(out)
            w.writerow(['测量时间','通道']+[f'{label} ({unit})' for label,unit in FIELDS.values()]+[
                '时基 (s/格)','量程 (V/格)','偏移 (V)','耦合','触发模式','触发信源','触发电平 (V)','采集状态','频率与周期来源','截图'])
            w.writerow([r.stamp.isoformat(timespec='milliseconds'),r.channel]+[r.values[k] for k in FIELDS]+
                       [float(st[':TIM:SCAL']),float(st[pre+'SCAL']),float(st[pre+'OFFS']),st[pre+'COUP'],
                        st[':TRIG:MODE'],st.get(':TRIG:EDGE:SOUR',''),st.get(':TRIG:EDGE:LEV',''),st[':TRIG:STAT'],'触发计数器，周期为换算值' if r.counter else '屏幕测量','屏幕.png'])
        stage.rename(target)
    return target

def signature(folder):
    return [(x.name,x.stat().st_size,x.stat().st_mtime_ns) for x in sorted(folder.iterdir())]

def undo_record(stack):
    _,_,path,expected,_=stack[-1]
    if not path.is_dir() or signature(path)!=expected:raise ValueError('实验记录已更改或移走，保留现状')
    dest=path.parent/'已撤回'/path.name
    dest.parent.mkdir(exist_ok=True)
    if dest.exists():raise ValueError('已撤回目录有同名记录')
    path.rename(dest)
    stack.pop()
    return ('波形数据' if path.parent.name=='波形数据' else '实验记录')+'已移到「已撤回」文件夹'

def handle_lab(scope,actions,cmd,events,folder):
    _,op,ch,n=cmd.split()
    if op not in NAMES or ch not in '01234':raise ValueError('未知实验操作')
    if op=='middle' and ch=='0':
        src=scope.settings().get(':TRIG:EDGE:SOUR','').upper()
        if not re.fullmatch('C[1-4]',src):raise ValueError('请先选择模拟通道作为边沿触发源')
        ch=src[-1]
    image=scope.screen() if op=='record' else None
    r=scan(scope,ch)
    events.put(('reading',(op,r)))
    if op=='record':
        try:
            folder=save_record(folder,r,image)
            actions.stack.append(('实验记录','record',folder,signature(folder),()))
        except OSError as exc:raise ValueError('无法写入实验记录：'+str(exc))
        events.put(('saved',folder/'屏幕.png'))
        events.put(('image',image))
        return '已保存屏幕和测量表  ·  '+folder.name
    if op=='cycles':
        scale,count=r.framing(int(n))
        if not math.isclose(float(scope.query(':TIM:SCAL?')),float(r.settings[':TIM:SCAL']),rel_tol=.0001):
            raise ValueError('时基在测量过程中变化，未继续调节')
        actions.perform(scope,'水平时基',f':TIM:SCAL {scale:.8E}')
        return f'时基已设为 {fmt(scale,"s")}/格，按实测频率约显示 {count:.3g} 个周期'
    if op=='middle':
        level=r.midpoint()
        if scope.query(':TRIG:TYPE?').upper()!='EDGE' or scope.query(':TRIG:EDGE:SOUR?').upper()!='C'+r.channel[-1]:
            raise ValueError('触发源已改变，未调整')
        if not math.isclose(float(scope.query(':TRIG:EDGE:LEV?')),float(r.settings[':TRIG:EDGE:LEV']),rel_tol=.0001):
            raise ValueError('电平在测量过程中变化，未继续调节')
        actions.perform(scope,'触发居中',f':TRIG:EDGE:LEV {level:.8E}')
        return '触发居中  ·  实际电平 '+fmt(float(scope.query(':TRIG:EDGE:LEV?')),'V')
    return r.summary()
