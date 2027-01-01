"""Shared SDS824X HD parameter definitions for UI, speech, model and USB validation."""
from dataclasses import dataclass,replace
import math,re,time
from terms import Setting,number,NUM,UNITS,CH,check_prefix
from lab import fmt,FIELDS

SPECS={}
ON={'开启':'ON','关闭':'OFF'}
SRC={f'通道{i}':f'C{i}' for i in range(1,5)}
COUP={'直流':'DC','交流':'AC','低频抑制':'LFREJect','高频抑制':'HFREJect'}
SLOPE={'上升沿':'RISing','下降沿':'FALLing'}
LIMIT={'小于':'LESSthan','大于':'GREATerthan','区间内':'INNer','区间外':'OUTer'}
MEAS={**FIELDS,'AMPL':('幅值','V'),'MEAN':('平均值','V'),'TOP':('顶值','V'),'BASE':('底值','V'),
      'STDEV':('标准差','V'),'RISE':('上升时间','s'),'FALL':('下降时间','s'),
      'DUTY':('正占空比','%'),'NDUTY':('负占空比','%'),'WID':('正脉宽','s'),'NWID':('负脉宽','s')}
UNITS2={**UNITS,'hz':1,'赫兹':1,'赫':1,'千赫':1e3,'千赫兹':1e3,'khz':1e3,'兆赫':1e6,'兆赫兹':1e6,'mhz':1e6,
        '格':1,'次':1,'帧':1,'分贝':1,'db':1,'%':1}
@dataclass(frozen=True)
class Spec:
    group:str
    key:str
    names:tuple
    values:dict
    unit:str=''
    lo:float=0
    hi:float=0
    example:str=''
    @property
    def name(self):return self.names[0]
    @property
    def editable(self):return bool(self.values or self.example)
    def say(self,value=None):
        return self.name+'设为'+(value or self.example or next(iter(self.values))) if self.editable else '查询'+self.name
    def encode(self,value):
        if not self.editable:raise ValueError('只能读取此参数')
        if self.values:
            for label,code in self.values.items():
                if value.casefold() in (label.casefold(),code.casefold()):return code
            raise ValueError('请选择 '+self.name+' 的有效选项')
        check_prefix(value)
        u=self.unit
        value=value.lower().removeprefix('每格').removesuffix('每格').replace('−','-')
        if value.startswith('百分之'):value=value[3:]+'%'
        match=re.fullmatch('('+NUM+')([a-zμ%一-龥]+)',value)
        if not match:raise ValueError('请带上单位，如 '+self.example)
        n,suffix=match.groups()
        kind=('s' if suffix.endswith(('秒','s')) else 'V' if suffix.endswith(('伏','特','v')) else
              'Hz' if suffix.endswith(('赫','兹','hz')) else 'dB' if suffix in ('db','分贝') else suffix)
        if suffix not in UNITS2 or kind!=u:raise ValueError('单位不匹配，请使用 '+u)
        x=float(f'{number(n)*UNITS2[suffix]:.12g}')
        if not self.lo<=x<=self.hi:raise ValueError(f'{self.name} 范围 {self.lo:g} 至 {self.hi:g} {u}')
        if u in ('%','次','帧'):
            if not x.is_integer():raise ValueError('需要整数')
            return str(int(x))
        return f'{x:.9E}'
    def display(self,raw):
        for label,token in self.values.items():
            if equal(raw,token):return label
        try:
            if self.unit in ('Hz','s','V','Sa/s'):return fmt(float(raw),self.unit)
            if self.unit:return f'{float(raw):g} '+self.unit
        except ValueError:pass
        return raw
    def setting(self,value=''):
        target=self.encode(value) if value else '?'
        return Setting(('查询'+self.name if not value else self.name+' '+self.display(target)),f'pro {self.key} {target}')

def add(key,names,values=None,unit='',low=0,high=0,example=''):
    key=':'+key
    SPECS[key]=Spec(group,key,tuple(names.split('|')),values or {},unit,low,high,example)
def num(key,names,unit,lo,hi,example):add(key,names,None,unit,lo,hi,example)

group='采集'
add('ACQ:TYPE','采集方式|采集类型|采样方式',{'普通':'NORMal','峰值检测':'PEAK',**{f'平均{i}次':f'AVERage,{i}' for i in (4,16,32,64,128,256,512,1024)}})
add('ACQ:MODE','采集模式|显示模式',{'时域':'YT','XY':'XY','滚动':'ROLL'})
add('ACQ:INT','插值|波形插值',ON)
add('ACQ:AMOD','捕获速度|捕获速率',{'快速':'FAST','慢速':'SLOW'})
add('ACQ:MDEP','存储深度|内存深度',{str(i)+suffix:str(i)+suffix for suffix,ns in [('k',(10,20,100,200)),('M',(1,2,10,20,50,100))] for i in ns})
add('ACQ:SEQ','分段采集|序列采集',ON)
num('ACQ:SEQ:COUN','分段帧数|序列帧数','帧',2,80000,'10帧')
add('ACQ:SRAT','采样率|采样速度|采样频率',unit='Sa/s')
add('ACQ:POIN','采样点数|记录长度',unit='点')
add('ACQ:RES','采集分辨率|垂直分辨率')
add('TRIG:STAT','采集状态|触发状态')
group='水平'
num('TIM:SCAL','水平时基|时基','s',1e-9,100,'100微秒')
num('TIM:DEL','水平延时|水平延迟|水平偏移','s',-10000,10000,'0秒')
add('TIM:WIND','时基缩放|缩放窗口|水平放大',ON)
num('TIM:WIND:SCAL','缩放时基|放大时基','s',1e-10,100,'1微秒')
num('TIM:WIND:DEL','缩放延时|放大延时','s',-10000,10000,'0秒')
num('TIM:REF:POS','水平参考位置|时基参考位置','%',0,100,'50%')
for i in range(1,5):
    group=f'CH{i}'
    k=f'CHAN{i}:'
    c=f'通道{i}'
    add(k+'SWIT',c,ON)
    num(k+'SCAL',c+'量程|'+c+'电压档','V',.0001,1000,'200毫伏')
    num(k+'OFFS',c+'垂直偏移|'+c+'偏移','V',-10000,10000,'0伏')
    add(k+'COUP',c+'耦合',{'直流':'DC','交流':'AC','接地':'GND'})
    add(k+'BWL',c+'带宽|'+c+'带宽限制',{'全带宽':'FULL','20兆赫':'20M'})
    add(k+'INV',c+'反相|'+c+'反向',ON)
    add(k+'PROB',c+'探头倍率|'+c+'探头衰减|'+c+'探头', {str(v)+'倍':str(v) for v in (1,2,5,10,20,50,100,200,500,1000)})
    num(k+'SKEW',c+'时延校正|'+c+'去偏斜|'+c+'延时','s',-1e-7,1e-7,'0纳秒')
group='触发'
add('TRIG:TYPE','触发类型|触发方式',{'边沿':'EDGE','脉宽':'PULSE','斜率':'SLOPe','间隔':'INTerval','窗口':'WINDow','欠幅':'RUNT','超时':'DROPout','视频':'VIDeo','延时':'DELay','串口':'UART','IIC':'IIC','SPI':'SPI','CAN':'CAN','LIN':'LIN'})
add('TRIG:MODE','触发模式',{'自动':'AUTO','正常':'NORMal','单次':'SINGle'})
add('TRIG:FREQ','触发频率|触发计频',unit='Hz')
add('TRIG:EDGE:SOUR','触发源|触发信源|边沿触发源',SRC)
add('TRIG:EDGE:SLOP','触发斜率|触发沿|边沿方向',{**SLOPE,'交替':'ALTern'})
num('TRIG:EDGE:LEV','触发电平|边沿电平','V',-10000,10000,'100毫伏')
add('TRIG:EDGE:COUP','触发耦合|边沿耦合',COUP)
add('TRIG:EDGE:NREJ','噪声抑制|触发噪声抑制|噪声滤除',ON)
add('TRIG:EDGE:HOLD','触发释抑|释抑模式',{'关闭':'OFF','时间':'TIME','事件':'EVENts'})
num('TRIG:EDGE:HLDT','释抑时间|触发释抑时间','s',8e-9,10,'1微秒')
num('TRIG:EDGE:HLDEV','释抑次数|释抑事件数','次',1,100000000,'10次')
for name,k in [('脉宽','TRIG:PULS:'),('斜率','TRIG:SLOP:')]:
    group=name+'触发'
    add(k+'SOUR',name+'触发源',SRC)
    add(k+'COUP',name+'耦合',COUP)
    add(k+'NREJ',name+'噪声抑制',ON)
    add(k+'LIM',name+'条件',LIMIT)
    num(k+'TLOW',name+'时间下限|'+name+'下限','s',2e-9,10,'1微秒')
    num(k+'TUPP',name+'时间上限|'+name+'上限','s',2e-9,10,'10微秒')
group='脉宽触发'
add('TRIG:PULS:POL','脉宽极性|脉冲极性',{'正脉冲':'POSitive','负脉冲':'NEGative'})
num('TRIG:PULS:LEV','脉宽电平|脉宽触发电平','V',-10000,10000,'100毫伏')
group='斜率触发'
add('TRIG:SLOP:SLOP','斜率方向',SLOPE)
num('TRIG:SLOP:HLEV','斜率高电平','V',-10000,10000,'200毫伏')
num('TRIG:SLOP:LLEV','斜率低电平','V',-10000,10000,'0伏')
for name,token in [('间隔','INT'),('窗口','WIND'),('欠幅','RUNT'),('超时','DROP')]:
    group=name+'触发'
    k='TRIG:'+token+':'
    add(k+'SOUR',name+'触发源',SRC)
    add(k+'COUP',name+'耦合',COUP)
    add(k+'NREJ',name+'噪声抑制',ON)
    if token in ('INT','RUNT'):
        add(k+'LIM',name+'条件',LIMIT)
        num(k+'TLOW',name+'时间下限','s',2e-9,10,'1微秒')
        num(k+'TUPP',name+'时间上限','s',2e-9,10,'10微秒')
    if token in ('INT','DROP'):
        num(k+'LEV',name+'触发电平','V',-10000,10000,'100毫伏')
        add(k+'SLOP',name+'触发沿',SLOPE)
    else:
        num(k+'HLEV',name+'高电平','V',-10000,10000,'200毫伏')
        num(k+'LLEV',name+'低电平','V',-10000,10000,'0伏')
    if token=='DROP':
        num(k+'TIME','超时时间','s',2e-9,10,'1微秒')
        add(k+'TYPE','超时类型',{'边沿':'EDGE','状态':'STATe'})
    if token=='RUNT':add(k+'POL','欠幅极性',{'正脉冲':'POSitive','负脉冲':'NEGative'})
    if token=='WIND':add(k+'TYPE','窗口类型',{'绝对':'ABSolute','相对':'RELative'})
group='显示'
for key,label,n in [('BACK','背光亮度|背光|屏幕亮度',80),('GRAT','网格亮度|栅格亮度',40),('INT','波形亮度|波形强度',60),('TRAN','菜单透明度|透明度',80)]:
    num('DISP:'+key,label,'%',1 if key=='BACK' else 0,100,f'{n}%')
add('DISP:TYPE','绘制方式|波形显示方式|绘图方式',{'矢量':'VECTor','点显示':'DOT'})
add('DISP:COL','色温|彩色余辉|彩色显示',ON)
add('DISP:AXIS','坐标轴|刻度轴',ON)
add('DISP:GRID','网格样式|网格类型',{'完整':'FULL','半格':'HALF','十字':'CROSs','关闭':'OFF'})
add('DISP:PERS','余辉|余晖|余辉时间',{'关闭':'OFF','无限':'INFinite',**{str(t)+'秒':str(t)+'S' for t in (1,5,10,30)}})
group='测量'
add('MEAS','测量显示|自动测量',ON)
add('MEAS:MODE','测量模式',{'简单':'SIMPle','高级':'ADVanced'})
add('MEAS:SIMP:SOUR','测量源|测量信源|简单测量源',SRC)
group='光标'
add('CURS','光标|游标',ON)
add('CURS:MODE','光标模式|游标模式',{'时间':'MANual,X','电压':'MANual,Y','双轴':'MANual,XY','跟踪':'TRACk','测量':'MEASure'})
add('CURS:SOUR1','光标源|光标信源',SRC)
for axis,u,example in [('X','s','10微秒'),('Y','V','100毫伏')]:
    for i in (1,2):num('CURS:'+axis+str(i),f'{axis}{i}光标|光标{axis}{i}|{axis}光标{i}',u,-10000,10000,example)
    add('CURS:'+axis+'DEL',axis+'光标差值|光标'+('时间差' if u=='s' else '电压差'),unit=u)
group='数学'
add('FUNC1','数学运算|数学通道|数学波形',ON)
add('FUNC1:OPER','运算类型|数学运算类型|数学运算符',{'加法':'ADD','减法':'SUBTract','乘法':'MULTiply','除法':'DIVision','绝对值':'ABSolute','微分':'DIFF','积分':'INTegrate','频谱':'FFT','平均':'AVERage','滤波':'FILTer'})
add('FUNC1:SOUR1','运算源1|第一运算源|数学源1',SRC)
add('FUNC1:SOUR2','运算源2|第二运算源|数学源2',SRC)
add('FUNC1:INV','数学反相|运算反相',ON)
num('FUNC1:POS','数学位置|运算位置','格',-10,10,'0格')
add('FUNC1:SCAL','运算量程')
num('FUNC1:AVER:NUM','运算平均次数','次',4,1024,'16次')
add('FUNC1:DIFF:DX','微分间距')
add('FUNC1:INT:OFFS','积分偏移')
add('FUNC1:FILT:TYP','滤波类型',{'低通':'LPASs','高通':'HPASs','带通':'BPASs','带阻':'BREJect'})
num('FUNC1:FILT:LFR','滤波低频截止','Hz',1,1e9,'1兆赫')
group='FFT 频谱'
add('FUNC1:FFT:WIND','频谱窗函数|FFT窗函数|频谱窗口',{'汉宁窗':'HANNing','矩形窗':'RECTangle','布莱克曼窗':'BLACkman','汉明窗':'HAMMing'})
add('FUNC1:FFT:MODE','频谱模式|FFT模式',{'普通':'NORMal','最大保持':'MAXHold',**{f'平均{i}次':f'AVERage,{i}' for i in (4,16,32,64,128)}})
add('FUNC1:FFT:UNIT','频谱单位|FFT单位',{'分贝伏':'DBVrms','有效伏':'Vrms','毫瓦分贝':'DBm'})
num('FUNC1:FFT:HCEN','频谱中心频率|FFT中心频率','Hz',0,1e9,'1兆赫')
num('FUNC1:FFT:SPAN','频谱跨度|频谱频宽|FFT跨度','Hz',1,2e9,'2兆赫')
add('FUNC1:FFT:POIN','频谱点数|FFT点数')
add('FUNC1:FFT:RLEV','频谱参考电平')
add('FUNC1:FFT:SCAL','频谱量程')

for idx in (2,3,4):
    for key,spec in tuple(SPECS.items()):
        if not key.startswith(':FUNC1'):continue
        newkey=key.replace('FUNC1','FUNC'+str(idx))
        prefix='第'+'零一二三四'[idx]+'组'
        SPECS[newkey]=replace(spec,key=newkey,group=spec.group+' '+str(idx),
                              names=tuple(prefix+name for name in spec.names))

def equal(a,b):
    try:return math.isclose(float(a),float(b),rel_tol=1e-6,abs_tol=1e-15)
    except ValueError:return a.upper().replace(' ','')==b.upper().replace(' ','')

def before_read(s,key):
    if key.startswith(':CHAN') and not key.endswith('SWIT') and s.query(key[:7]+'SWIT?') not in ('ON','1'):
        raise ValueError('先打开 CH'+key[5])
    if key.startswith(':CURS:') and key[6] in 'XY':
        mode=s.query(':CURS:MODE?').upper()
        if s.query(':CURS?')!='ON' or not mode.startswith('MAN') or key[6] not in mode.split(',')[-1]:
            raise ValueError('先开启光标，选择对应的时间、电压或双轴模式')
    for prefix,kind in [(':TRIG:EDGE:','EDGE'),(':TRIG:PULS:','PULS'),(':TRIG:SLOP:','SLOP'),(':TRIG:INT:','INT'),(':TRIG:WIND:','WIND'),(':TRIG:DROP:','DROP'),(':TRIG:RUNT:','RUNT')]:
        if key.startswith(prefix) and not s.query(':TRIG:TYPE?').upper().startswith(kind):
            raise ValueError('先将触发类型设为'+SPECS[':TRIG:TYPE'].display({'PULS':'PULSE','SLOP':'SLOPe','INT':'INTerval','WIND':'WINDow','DROP':'DROPout'}.get(kind,kind)))

def guard(s,k):
    keys=[]
    if k.endswith((':LEV',':HLEV',':LLEV')):keys=[k.rsplit(':',1)[0]+':SOUR']
    elif k.startswith(':CHAN') and k.endswith((':SCAL',':OFFS')):keys=[k[:7]+'PROB']
    elif k.startswith((':CURS:X',':CURS:Y')):keys=[':CURS:MODE',':CURS:SOUR1']
    elif k.startswith(':FUNC') and k.count(':')>=3:keys=[k[:6]+':OPER']
    return tuple(s.query(x+'?') for x in keys)

def write(s,k,target):
    if not re.fullmatch(r'[A-Za-z0-9.+-]+(?:,[A-Za-z0-9.+-]+)?',target):raise ValueError('无法恢复原始参数')
    if k.endswith(':PROB'):target='VALue,'+target
    s.write(k+' '+target)
    time.sleep(.18)
    return s.query(k+'?')

def validate_target(key, value):
    """Check a wire value in base units for every setting entry point."""
    spec = SPECS.get(key)
    if not spec or not spec.editable:
        raise ValueError('参数不可用')
    if spec.values:
        if value not in spec.values.values():
            raise ValueError('参数选项不可用')
    else:
        x = float(value)
        if not math.isfinite(x) or not spec.lo <= x <= spec.hi:
            raise ValueError(f'{spec.name} 范围 {spec.lo:g} 至 {spec.hi:g} {spec.unit}')
        if spec.unit in ('%', '帧', '次') and not value.isdigit():
            raise ValueError('需要整数')


def perform(s,actions,cmd):
    _,k,v=cmd.split()
    spec=SPECS.get(k)
    if not spec:raise ValueError('不支持该参数')
    before_read(s,k)
    old=s.query(k+'?')
    if v=='?':return spec.name+'  ·  '+spec.display(old)
    validate_target(k, v)
    if not re.fullmatch(r'[A-Za-z0-9.+-]+(?:,[A-Za-z0-9.+-]+)?',old):
        raise ValueError('当前读数无效，未写入')
    if k==':TRIG:TYPE' and old.upper().startswith(v.upper()):return spec.name+'  ·  '+spec.display(old)
    if v in SRC.values() and s.query(':CHAN'+v[-1]+':SWIT?')!='ON':raise ValueError('请先打开 CH'+v[-1])
    if ':FFT:' in k and s.query(k[:6]+':OPER?').upper()!='FFT':raise ValueError('先把运算类型设为频谱')
    extra=guard(s,k)
    actual=write(s,k,v)
    if not equal(old,actual):actions.stack.append((spec.name,'pro '+k,old,actual,extra))
    msg=spec.name+'  ·  '+spec.display(actual)
    if not equal(actual,v):
        if spec.values or equal(old,actual):raise ValueError('仪器未采用该档位，当前 '+msg)
        msg+='  ·  仪器已取整或限幅'
    return msg

def restore(s,stack):
    name,code,old,actual,extra=stack[-1]
    k=code.split()[1]
    before_read(s,k)
    if guard(s,k)!=extra or not equal(s.query(k+'?'),actual):raise ValueError('相关设置已变化，未覆盖仪器')
    if not equal(write(s,k,old),old):raise ValueError('未恢复原值，请核对仪器')
    stack.pop()
    return '已撤回 '+name+'  ·  '+SPECS[k].display(old)
