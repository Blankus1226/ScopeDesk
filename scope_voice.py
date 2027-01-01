"""Chinese controls derived from the same definitions as the parameter editor."""
import re
from instrument import SPECS,MEAS,ON,CH,Setting,number
from terms import correct, check_prefix
from lab import parse_lab

LOCAL={
 '打开实验报告':'report','生成实验报告':'report','导出实验报告':'report','打开设备识别':'devices',
 '打开完整控制':'controls','打开控制面板':'controls','打开语音手册':'controls','打开实验助手':'lab',
 '打开截图文件夹':'folder','打开实验记录':'records','打开上次截图':'last','复制读数':'copy',
 '打开自动刷新':'live','开启自动刷新':'live','关闭自动刷新':'pause','停止自动刷新':'pause',
 '重新连接示波器':'connect','重新连接':'connect','关闭控制面板':'hide','关闭完整控制':'hide',
 '关闭实验助手':'hidelab','打开模型设置':'model','打开个人口令':'alias','打开上下文记录':'history'}
SET=r'(?:设置为|设定成|设置成|设置到|调整为|调整到|调整成|调节为|调节到|设为|设到|设成|改为|改到|换为|改成|换成|切换到|切换为|切到|调成|调至|调为|调到|选择|置为|采用|用|开到|降到|升到|变为|设定为|设置|设)'
QUERY=r'(?:查询|查看|读取|读出|看看|查一下|查查|看一下|报一下|告诉我|测一下|测量|测一测|测|获取|读一下)'
SWITCH={'打开':'开启','启用':'开启','开启':'开启','显示':'开启','接通':'开启','关闭':'关闭','关掉':'关闭','禁用':'关闭','停用':'关闭','隐藏':'关闭'}
NAMES={n.lower():spec for spec in SPECS.values() for n in spec.names}
READINGS={name:code for code,(name,u) in MEAS.items()}
READINGS.update({'占空比':'DUTY','脉宽':'WID','振幅':'AMPL','均方根':'RMS','峰峰电压':'PKPK','上升沿时间':'RISE','下降沿时间':'FALL'})
def clean(t):
    check_prefix(t)
    t = re.sub(r'M[Hh][Zz]', '兆赫', t)
    t=re.sub(r'^(?:请你|请|麻烦你|麻烦|帮我|给我|帮忙|把|将|现在|一下|[,，])+','',t.strip('。！!,， ')).lower()
    t=re.sub(r'(?:一下|吧|啦|谢谢|了)+$','',t)
    t=re.sub(r'第?(?:通道|ch|c)([1-4一二两三四])(?!\d)|第?([一二两三四1-4])(?:号|个)?(?:通道|路)',lambda m:'通道'+str(int(number(m[1] or m[2]))),t)
    t=re.sub(r'(?<=[xy源标])([一二])',lambda m:str(int(number(m[1]))),t)
    t=re.sub(r'第([1234])组',lambda m:'第'+'零一二三四'[int(m[1])]+'组',t)
    t=t.removeprefix('第一组') if '实验' not in t else t
    t=t.replace('的','').replace('游标','光标').replace('余晖','余辉').replace('艾弗艾弗踢','fft')
    return t
def target(spec,raw):
    v=raw
    if spec.values:
        v=re.sub('[零〇一二两三四五六七八九十百千]+(?=倍|秒|次|兆赫|帧)',lambda m:str(int(number(m[0]))),v)
        v={'开':'开启','打开':'开启','关':'关闭','关掉':'关闭','启用':'开启','正常采集':'普通','峰值':'峰值检测',
           '20mhz':'20兆赫','20兆赫兹':'20兆赫','20兆':'20兆赫','点':'点显示','向量':'矢量',
           'x轴':'时间','y轴':'电压','xy轴':'双轴','正':'正脉冲','负':'负脉冲','汉宁':'汉宁窗',
           '海宁窗':'汉宁窗','汉明':'汉明窗','矩形':'矩形窗','快速傅里叶变换':'频谱','傅里叶变换':'频谱',
           '无限余辉':'无限','无限期':'无限','滚动模式':'滚动','边沿触发':'边沿','脉宽触发':'脉宽',
           '斜率触发':'斜率','交流耦合':'交流','直流耦合':'直流','接地耦合':'接地'}.get(v,v)
        if spec.key.endswith(':PROB'):v=re.sub(r'(\d+)[x×]',r'\1倍',v)
        if spec.key==':ACQ:MDEP':
            v=re.sub(r'([一二五十百\d]+)(兆|千)点?',lambda m:str(int(number(m[1])))+('M' if m[2]=='兆' else 'k'),v)
        if spec.key==':ACQ:TYPE' and v=='正常':v='普通'
    return spec.setting(v)
def direct(body):
    t=clean(body)
    if t in ('看看波形质量','检查波形质量','检查信号质量'):return parse_lab('分析波形')
    if t in ('取消自动刷新','取消光标','取消余辉'):t=t.replace('取消','关闭')
    if t in LOCAL:return Setting(t,'ui '+LOCAL[t])
    m=re.fullmatch(r'(?:导出|保存|下载)(通道[1-4])?(?:原始)?(?:波形数据|采样点|采样数据|波形csv|波形文件)(通道[1-4])?',t)
    if m and not all(m.groups()):
        ch=(m[1] or m[2] or '0')[-1]
        return Setting('导出波形数据'+(' CH'+ch if ch!='0' else ''),'wave '+ch)
    read=t.rstrip('？?')
    m=re.fullmatch(QUERY+r'(?:一下)?(?:当前|现在)?(.+?)(?:是多少|多少|多大)?|(?:当前|现在)?(.+?)(?:是多少|多少|多大)',read)
    if m:
        item=m[1] or m[2]
        if item in NAMES:return NAMES[item].setting()
        ch=re.findall(r'通道([1-4])',item)
        what=re.sub('通道[1-4]','',item)
        if len(ch)<=1 and what in READINGS:
            code=READINGS[what]
            name,u=MEAS[code]
            return Setting(name+' ('+u+')','measure '+code+' '+(ch or ['0'])[0])
    if '?' in t or '？' in t:return None
    if re.fullmatch(r'(?:使用|开启|打开|切到|切换到)?(?:普通|峰值检测|平均[零一二两三四五六七八九十百千\d]+次)采集',t):
        return target(SPECS[':ACQ:TYPE'],re.sub('^.*?(?=普通|峰值检测|平均)','',t)[:-2])
    if t.startswith('平均次数') and re.match('平均次数'+SET,t):t='采集方式设为平均'+re.sub('^平均次数'+SET,'',t).removesuffix('次')+'次'
    for verb,label in SWITCH.items():
        if t.startswith(verb):name=t[len(verb):]
        elif t.endswith(verb):name=t[:-len(verb)]
        else:continue
        spec=NAMES.get(name)
        if spec and spec.values==ON and not spec.key.endswith('SWIT'):return spec.setting(label)
        if name=='余辉' and label=='关闭':return NAMES['余辉'].setting(label)
    m=re.fullmatch(r'(?:切换到|换成|改用|切到|选择|设置为|采用|使用|用)(.+?)触发',t)
    if m and m[1] in NAMES['触发类型'].values:return target(NAMES['触发类型'],m[1])
    m=re.fullmatch(r'(?:把)?(?:这个)?(?:波形|采集方式)?(?:设为|设置成|改成|切换到|改用|切到|选择|设置为|采用|使用|用)(.+?)采集',t)
    if m and m[1].startswith(('平均','峰值','普通')):return target(NAMES['采集方式'],m[1])
    leading=re.match(r'^(?:设置一下|调节一下|调一下|调整一下|切换一下|设置|设定|调整|调节|切换|设|调)',t)
    if leading:
        rest=t[leading.end():]
        for name in sorted(NAMES,key=len,reverse=True):
            if not rest.startswith(name):continue
            v=re.sub(r'^(?:为|到|至|成|是|设为|设置为|调到|调为|调成|改为|改成)','',rest[len(name):])
            if not v or name in ('通道1','通道2','通道3','通道4'):continue
            return target(NAMES[name],v)
    for match in re.finditer(SET,t):
        name=t[:match.start()]
        v=t[match.end():]
        if name in NAMES and v:
            spec=NAMES[name]
            if spec.key.endswith('SWIT') and v not in ('开','关','开启','关闭','打开','关掉'):continue
            return target(spec,v)
    return None

# Extra linguistic forms are sent to the local model for a constrained choice.
# Values and channel numbers can only originate from a validated slot in the utterance.
PARAPHRASES=[
 (r'(?:我想|我要|帮我)?(?:把|将)?(?:这次|这组)?实验(?:记录|结果|数据)?(?:整理成|做成|生成|写成|导出成)(?:一份|一个)?(?:实验)?报告','打开实验报告'),
 (r'(?:我想|我要)?(?:选择|更换|切换)(?:一下)?(?:示波器型号|示波器|通信方式|通信层)','打开设备识别'),
 (r'(?:让|把)?(?:这条|当前|这个)?波形(?:看起来)?(?:再)?亮(?:一点)?到(.+)','波形亮度设为{}'),
 (r'(?:我想|我要|想要|想)?(?:看|用|切成|改用)(?:一下)?(?:频域|频谱|傅里叶变换|fft)(?:分析|运算|模式)?','运算类型设为频谱'),
 (r'(?:我想|我要|想要|想)?(?:用|换用|换)(?:一下)?(.+窗)(?:做|分析|看)(?:频谱|fft)','频谱窗函数设为{}'),
 (r'(?:我想|我要|想要|想)?(?:用|做|开|来个|进行)(.+次)(?:的)?平均(?:采集|降噪|一下)?','采集方式设为平均{}'),
 (r'(?:让|拿|用)?(通道[1-4])(?:来|当作|作为|做|当)(?:测量|测量源|测量信源)','测量源设为{}'),
 (r'(?:让|拿|用)?(通道[1-4])(?:来|当作|作为|做|当)(?:触发|触发源|触发信源)','触发源设为{}'),
 (r'(?:我想|我要|想)?(?:看看|看|查查|了解)(?:一下)?(?:当前)?每秒(?:采集|采样|采)(?:了)?多少(?:个)?点','查询采样率'),
 (r'(?:我想|我要|想)?(?:把)?(?:这组|当前|眼前|这次)(?:实验|测量|信号|波形)(?:的)?(?:结果|数据)?(?:存个档|存档|记下来|留个底|存起来)','记录这一组'),
 (r'(?:我想|我要|想)?(?:听听|听一下|听)(?:现在|当前|这组)?(?:的)?(?:测量值|测量结果|读数)','播报读数'),
 (r'(?:给我|帮我)?(?:评估|检测|判断|看看|检查)(?:一下)?(?:现在|当前|这路)?(?:的)?(?:信号|波形)(?:怎么样|质量|情况|参数)','分析波形'),
 (r'(?:我想|我要|想)?(?:让|把)?(?:一屏|整个屏幕|屏幕上|屏幕里)(?:能)?(?:放下|容纳|看到|看见|装下|放|看)(.+个周期)','显示{}'),
 (r'(?:让|把)?触发(?:点|位置|水平|电平)(?:放|放到|移到|调到|设在|放在)(?:波形|信号)?(?:的)?(?:正中间|正中|一半|中间位置)','触发居中'),
 (r'(?:我想|我要|想)?(?:将|把)?(?:现在|当前|这条|这段)?波形(?:的)?(?:采样值|采样点|数据)(?:存成|保存为|另存为|导出成)csv','导出波形数据')]
def options(body):
    t=clean(body)
    if len(t)>60 or re.search(r'不要|不用|取消|别|或者|然后|同时|之前|已经|再把|如果|的话|他说|怎么做|[;；]',t):return {}
    choices={}
    def add(line):
        try:setting=direct(line) or parse_lab(line)
        except (ValueError,OverflowError):return
        if setting:choices[setting.title.replace(' ','')]=setting
    for pattern,line in PARAPHRASES:
        m=re.fullmatch(pattern,t)
        if m:add(line.format(*m.groups()))
    # Allow conversational word order. Never pass unqualified numbers to the model.
    simple=re.sub(r'^(?:我想要|我想|我要|我希望|帮忙给|给咱们|咱们|咱|劳驾|我需要|能给我|换个|请帮忙|需要|想要|想)+','',t)
    simple=re.sub(r'^(?:把|让|将|给|看下|看看这个|麻烦|帮我)+','',simple)
    simple=re.sub('(?:弄成|改一下为|调一下到|给调到|给设成|变成|换到|帮我设成|帮我调成|就用|用上|放到|调成个|放在|定在|放成|设在|调整至|变到|放到|改用|用到)','设为',simple)
    simple=re.sub(r'(?:可以了|就好|就行|左右|就可以|就够了|好了)$','',simple)
    for old,new in [('垂直灵敏度','量程'),('垂直刻度','量程'),('垂直档位','量程'),('垂直标度','量程'),
                    ('每格电压','量程'),('上下位置','垂直偏移'),('垂直位置','垂直偏移'),('直流分量偏置','垂直偏移'),
                    ('水平刻度','水平时基'),('时间刻度','水平时基'),('时间档','水平时基'),('水平扫描速度','水平时基'),
                    ('触发门槛','触发电平'),('触发阈值','触发电平'),('光迹亮度','波形亮度'),('栅线亮度','网格亮度'),
                    ('探头衰减系数','探头倍率'),('输入耦合','耦合'),('普通采样','普通'),('峰值捕获','峰值检测'),
                    ('信号源','信源'),('快速傅里叶变换','频谱'),('傅里叶变换','频谱'),('采集平均次数','平均次数'),
                    ('峰峰电压','峰峰值'),('真有效值','有效值'),('电压均方根','有效值'),('延迟校正','时延校正')]:
        simple=simple.replace(old,new)
    if simple!=t:add(simple)
    m=re.fullmatch(r'(?:把|让|用)?(.+?)(?:来做|来当|当作|作为|做|当|用于)(.+)',simple)
    if m and m[2] in NAMES:add(m[2]+'设为'+m[1])
    return choices
