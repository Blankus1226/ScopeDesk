"""Local SDS824X terminology, dimensions and explicit parameter commands."""
import re
import unicodedata
from dataclasses import dataclass

@dataclass(frozen=True)
class Setting:
    title: str
    command: str

def correct(text):
    text=unicodedata.normalize('NFKC',text)
    text=re.sub(r'(?<=[\u4e00-\u9fff0-9])\s+(?=[\u4e00-\u9fff0-9a-zA-Z])','',text.strip())
    substitutions=[
        (r'噪声[意抑益易][治制置]','噪声抑制'),
        (r'测量[员原园圆元](?=.{0,5}(?:路|通道|[Cc][Hh]?[1-4]))','测量源'),
        (r'水平[延岩严沿言][时迟池](?=.{0,10}(?:调|设|改|秒))','水平延时'),
        (r'[麦卖脉]宽(?=触发|条件|上限|下限|极性|时间|耦合|电平|噪声|[。!]|$)','脉宽'),
        (r'(?:锦谱|平谱|频普|评谱)(?=窗|疮|中心|跨度|单位|模式|[。!]|$)','频谱'),
        (r'(?<=频谱)[疮创窗](?:涵|韩|函)数','窗函数'),
        (r'[汉韩汗][宁凝][窗疮创]','汉宁窗'),
        (r'[汉韩汗][明名][窗疮创]','汉明窗'),
        (r'波型(?=数据|亮度|文件|分析|图|[。!]|$)','波形'),
        (r'^(?:各|侧|策)一下(?=通道|频率|[风峰]峰|峰风|周期|有效值)','测一下'),
        (r'风峰[值直]','峰峰值'),
        (r'(?<=通道)移(?=设为|改成|量程|偏移|耦合|带宽)','一'),
        (r'(?<=通道)(?:幺|妖|衣)(?=的|量程|探头|耦合|触发|打开|关闭|[。!]|$)','一'),
        (r'(?<=触发)(?:事宜|示意|释义|是以)(?=时间|次数|模式|设|调)','释抑'),
        (r'(?:余晖|余灰|鱼辉)(?=设|时|调|改|[。!]|$)','余辉'),
        (r'(?:光彪|光标儿|光飙|游标)','光标'),
        (r'(?:衰减比|探头背率|探头倍铝|探头倍数|探头衰减系数)','探头倍率'),
        (r'(?:占空笔|占空币|占空壁|占孔比)','占空比'),
        (r'(?<=采)[洋样]率','样率'),
        (r'(?<=频谱)(?:窗涵数|窗韩数|窗函数)','窗函数'),
        (r'(?<=通道)([一二三四1234])反向',r'\1反相'),
        (r'(?<=\d)个(?=毫伏|伏特|伏|微秒|毫秒|秒)',''),
        (r'(?<=通道)([一二三四1234])(?:的)?探头挡位',r'\1探头倍率'),
        (r'^((?:你好|喂|请)?[,。! ]*)[士事是市直试世示视制十四式][播波博拨玻][气器弃期七其奇]',r'\1示波器'),
        (r'[处触出初楚储促][发法罚筏](?=电|點|点|沿|源|信|模式|斜|水|阈|方式|通道)','触发'),
        (r'(触发|触发的|门限|高|低)[电店点垫][频凭瓶平屏评苹]',r'\1电平'),
        (r'(?<=触发)[圆原园元缘]','源'),
        (r'触发(?:阈值|门限|电压|水平|阀值)','触发电平'),
        (r'上[升生身]([延严言盐沿岩颜炎])','上升沿'),
        (r'下[降将奖]([延严言盐沿岩颜炎])','下降沿'),
        (r'(?:十几|时机|实际|石基|时积|时级|时鸡|时间基准|水平时标|时间轴|水平档位)(?=.{0,10}(?:秒|调|档|增大|减小|缩小|设置|改为|改成|[0-9][numμ]?s))','时基'),
        (r'([调增减大小]整?)(时机|实际|石基|时级)',r'\1时基'),
        (r'([开关]启?|打开|关闭|显示|隐藏|第[1234一二三四]个?)[同通铜][道到导]',r'\1通道'),
        (r'(?<=触发)[点电][平屏频瓶]','电平'),
        (r'(?<=触发)电[品评]','电平'),
        (r'(?:时机|实际|时积|石机|十级|石基|时级|时鸡|时间基准|时间轴|水平档位)(?=.{0,8}(?:调|秒|[nμum]?s|设置|改为))','时基'),
        (r'(?<=时基)[掉调](?:大衣|小衣)(?=[档挡])',lambda m:'调大一' if '大' in m[0] else '调小一'),
        (r'(?:撤销|撤回|撤消|车回|澈回|撤毁)(?:上一步|上一条|上个操作|语音识别|刚才的操作)?','撤回'),
        (r'峰[峰风]值|风风值|峰峰直|疯疯值','峰峰值'),
        (r'(?<=[0-9一二三四五六七八九十百千])[微威维](?:伏|幅|服|福|付)','微伏'),
        (r'([开关]|打开|关闭|显示|隐藏|第[1234一二三四]个?)[同通铜][道到导]',r'\1通道'),
        (r'(?:同道|通到|通导|铜道)(?=[一二三四1234])','通道'),
        (r'(?:耦和|偶合|偶和|藕合|藕和|欧合)','耦合'),
        (r'(?:量成|粮程|亮程|两成|量层)(?=.{0,8}(?:伏|[vV]))','量程'),
        (r'(?:挡位|档未)','档位'),
        (r'(?<=[0-9零〇一二两三四五六七八九十百千万])(?:好|毫|豪|号)[付复幅福浮服弗伏负符辅]特?','毫伏'),
        (r'(?<=[0-9零〇一二两三四五六七八九十百千万])[付复幅福浮服弗负符辅]特?','伏'),
        (r'(?<=[0-9零〇一二两三四五六七八九十百千万])(?:好|豪|毫)(?:秒|苗|妙)','毫秒'),
        (r'(?<=[0-9零〇一二两三四五六七八九十百千万])[微威维为](?:妙|秒|苗)','微秒'),
        (r'(?<=[0-9零〇一二两三四五六七八九十百千万])[纳那拿](?:妙|秒|苗)','纳秒'),
        (r'(?:接图|节图|截图|截个图|截一张图|截张图|截屏幕|杰图)','截图'),
        (r'(?:菜机|彩集|采极|采机|采及|采级)','采集'),
    ]
    for pattern,replacement in substitutions:
        text=re.sub(pattern,replacement,text)
    return text

def number(s):
    digits='零一二三四五六七八九'
    s=s.replace('负','-').replace('零下','-').replace('点','.').replace('两','二').replace('〇','零')
    s=s.translate(str.maketrans(digits,'0123456789'))
    if not any(x in s for x in '十百千'):return float(s)
    sign=-1 if s.startswith('-') else 1
    head,_,tail=s.lstrip('+-').partition('.')
    result=0
    for token,factor in [('千',1000),('百',100),('十',10)]:
        if token in head:
            part,head=head.split(token,1)
            result+=int(part or '1')*factor
    return sign*(result+int(head or '0')+float('0.'+tail))

UNITS={'纳秒':1e-9,'ns':1e-9,'微秒':1e-6,'us':1e-6,'μs':1e-6,'毫秒':.001,'ms':.001,'秒':1,'s':1,
       '伏特':1,'伏':1,'v':1,'毫伏':.001,'毫伏特':.001,'mv':.001,'微伏':1e-6,'uv':1e-6,'μv':1e-6}
NUM=r'[负+-]?(?:[0-9零〇一二三四五六七八九两十百千]+(?:[.点][0-9零〇一二三四五六七八九]+)?|\.[0-9]+)'
QUANTITY=re.compile('('+NUM+')('+'|'.join(sorted(UNITS,key=len,reverse=True))+r')(?![a-z])',re.I)
CH=re.compile(r'(?:通道|CH|C)第?([1-4一二三四两])(?![0-9])|(?<![0-9])([1-4一二三四两])(?:个|号|路)?(?:通道|路)',re.I)

def check_prefix(text):
    # Case folding an SI prefix can change a value by nine orders of magnitude.
    if re.search(r'(?<=[0-9.零一二三四五六七八九十百千两])\s*(?:m[Hh][zZ]|M[vVsS])(?![a-zA-Z])', text):
        raise ValueError('请核对单位大小写。请用 MHz（兆赫）、mV（毫伏）或 ms（毫秒）')


def parameter(text):
    """Return None for other intents, or reject an ambiguous parameter before any I/O."""
    t=re.sub(r'\s+','',correct(text)).replace('−','-')
    t=re.sub(r'(?<=\d)个(?=毫伏|伏特|伏|微秒|毫秒|秒)','',t)
    check_prefix(t)
    channels=list(CH.finditer(t))
    ch=int(number(channels[0][1] or channels[0][2])) if len(channels)==1 else None
    values=QUANTITY.findall(t)
    if len(values)>1 or len(channels)>1:raise ValueError('一次只能设置一个通道和一个数值')
    if re.search('然后|并且|同时|再把|或是|以及|截图|暂停|刷新|停止|开始采集',t) and values:
        raise ValueError('请一次只说一个操作')
    if re.search(r'截图|刷新|停止采集|单次采集|关闭语音',t) and re.search('电平|时基|量程|偏移|耦合|通道|带宽|触发源',t):
        raise ValueError('一次只说一个操作')
    if re.search('通道[5-9]|[5-9]号通道|通道五|第五路|[Cc][Hh][5-9]',t):
        raise ValueError('这台示波器只有 CH1 到 CH4')
    if re.search('复位|关机|校准|输出|清除数据|删除|阻抗|短路|探头|电源|信号发生器',t):
        raise ValueError('该操作请在示波器面板上完成')
    if re.search('测[一下量个测]|测测|查询|读[取出一]|查看|看一下|显示一下|获取|报一下|测频率|测周期|多少|多大|测峰峰值',t) and not values:
        for name,token,unit in [('频率','FREQ','Hz'),('周期','PER','s'),('峰峰值','PKPK','V'),('有效值','RMS','V'),('最大值','MAX','V'),('最小值','MIN','V'),('幅值','AMPL','V'),('平均值','MEAN','V')]:
            if name in t:return Setting(name+' ('+unit+')','measure '+token+' '+str(ch or 0))
        if '触发电平' in t:return Setting('触发电平 (V)','read :TRIG:EDGE:LEV')
        if '时基' in t:return Setting('时基 (s/格)','read :TIM:SCAL')
        if ch and '量程' in t:return Setting(f'CH{ch} 量程 (V/格)',f'read :CHAN{ch}:SCAL')
    if re.search('打开|启用|开启|关闭|关掉|关上|禁用|取消|切到|切换|设置|设为|改成|调成|换成|使用|反相',t) and ch and not values:
        off=bool(re.search('关掉|关闭|禁用|取消|关上|全带宽',t))
        if '反相' in t or '反向' in t:
            return Setting(f'CH{ch} '+('关闭反相' if off else '开启反相'),f':CHAN{ch}:INV '+('OFF' if off else 'ON'))
        if '带宽' in t or '限带' in t:
            if not off and not re.search('20[Mm兆]|二十兆|限带|带宽限制',t):
                raise ValueError('支持 20 MHz 限带和全带宽')
            return Setting(f'CH{ch} '+('全带宽' if off else '20 MHz 限带'),f':CHAN{ch}:BWL '+('FULL' if off else '20M'))
    if values:
        if re.search('打开|开启|关闭|禁用|隐藏|显示|同时|还要|接着|并且|然后|再调|再设',t):
            raise ValueError('请分开说通道开关和数值设置')
        if re.search('毫安|安培|频率|周期|峰峰值|幅度|有效值|上升沿|下降沿|带宽|脉宽|延迟触发|占空比|电流',t):
            raise ValueError('请指定一个可调参数，不能把测量值当成量程')
        if re.search(r'\d+[kK兆千][伏vV]|\d[.点]\d+[.点]\d|\d[,，]\d|[0-9]万|[0-9][eE][+-]?[0-9]|[+负-]{2}',t):raise ValueError('数字不明确，请用小数和单位')
        if re.search('水平延时|水平延迟|水平偏移|触发延迟|时基延迟',t):
            raw,unit=values[0]
            if unit.lower().endswith(('伏','特','v')) or not re.search('设|调|改|置为',t):raise ValueError('水平延时需要时间单位')
            from instrument import validate_target
            target = f'{number(raw)*UNITS[unit.lower()]:.8E}'
            validate_target(':TIM:DEL', target)
            return Setting('水平延时 '+raw+' '+unit, ':TIM:DEL '+target)
        if not re.search(r'设置|设成|设为|设到|设定|设在|改成|调|改|切换|变成|换成|置为|调整|定为|降到|升到|变为|改为|请把|请将|给我',t):
            raise ValueError('请明确说出要设置的参数，例如“触发电平设为 200 毫伏”')
        if re.search(r'增加|减少|上调|下调|提高了|降低了|调高(?!到)|调低(?!到)|[加减]上?',t):
            raise ValueError('请说出目标值，例如“设置为 200 毫伏”')
        raw,unit=values[0]
        unit=unit.lower()
        magnitude=number(raw)
        value=magnitude*UNITS[unit]
        voltage=unit.endswith(('伏','特','v'))
        suffix='V' if voltage else 's'
        scale={1:'',.001:'m',1e-6:'μ',1e-9:'n'}[UNITS[unit]]
        label=f'{magnitude:g} {scale}{suffix}'
        if '触发' in t or '电平' in t:
            if not voltage or re.search('时基|量程|偏移|耦合|触发源',t):
                raise ValueError('触发电平请使用 V 或 mV，不能同时修改其他参数')
            if ch:raise ValueError('请先单独选好触发源，再设置触发电平')
            key,title=':TRIG:EDGE:LEV','触发电平'
        elif re.search('时基|水平时间|每格时间|时间档|时间每格|扫描时间',t):
            if voltage or ch or not 1e-9<=value<=100:raise ValueError('时基请用秒、毫秒、微秒或纳秒')
            key,title=':TIM:SCAL','水平时基'
            label+='/格'
        elif ch and voltage:
            if re.search('偏移|垂直位置|偏置',t):
                key,title=f':CHAN{ch}:OFFS',f'CH{ch} 垂直偏移'
            else:
                if value<=0:raise ValueError('电压量程必须大于零')
                key,title=f':CHAN{ch}:SCAL',f'CH{ch} 量程'
                label+='/格'
        else:raise ValueError('请说清是触发电平、水平时基还是某个通道的量程')
        from instrument import validate_target
        target = f'{value:.8E}'
        validate_target(key, target)
        return Setting(title+'  '+label, key+' '+target)
    if re.search('水平延时|水平延迟|水平偏移|触发延迟|时基延迟',t) and re.search('归零|置零|清零',t):
        return Setting('水平延时归零',':TIM:DEL 0')
    if ch and re.search('垂直偏移|垂直位置|偏移量|偏置',t) and re.search('清零|归零|置零|居中',t):
        return Setting(f'CH{ch} 垂直偏移归零',f':CHAN{ch}:OFFS 0')
    if re.search('触发电平|触发阈值|电压档|电压挡|量程|偏移|偏置',t) or ('时基' in t and re.search(r'[0-9]|设置为|调到|调成|设为',t)):
        raise ValueError('请带上目标数值和单位，例如 200 毫伏或 1 毫秒')
    if re.search('耦合|触发源|触发信源|触发模式|上升沿|下降沿',t) and re.search('时基|截图|开始采集|停止|量程|打开|关闭',t):
        raise ValueError('请分开设置这些参数')
    if not re.search('改|调|换|设|用|选|打开|启用|采用|切|触发源|触发信源|触发模式|耦合|作为触发|沿触发',t):return None
    if re.search(r'触发(?:信)?源|作为触发|作为信源',t):
        if not ch:raise ValueError('请指定触发源，例如“触发源设为通道二”')
        return Setting(f'触发源 CH{ch}',f':TRIG:EDGE:SOUR C{ch}')
    for word,token in [('上升沿','RISing'),('下降沿','FALLing'),('交替沿','ALTern')]:
        if word in t and not ch:return Setting('触发斜率 '+word,':TRIG:EDGE:SLOP '+token)
    if '触发' in t and not ch and t not in ('单次触发','示波器单次触发'):
        for word,token in [('正常','NORMal'),('普通','NORMal'),('自动','AUTO'),('单次','SINGle')]:
            if word in t:return Setting('触发模式 '+word,':TRIG:MODE '+token)
    if ch:
        for word,token in [('交流','AC'),('直流','DC'),('接地','GND'),('AC','AC'),('DC','DC'),('GND','GND')]:
            if word in t.upper():
                return Setting(f'CH{ch} 耦合 {token}',f':CHAN{ch}:COUP {token}')
    return None

def is_undo(text):
    return bool(re.fullmatch(r'(?:示波器[,。! ]*)?(?:请|帮我|给我)?(?:撤回|撤销|撤消|回退|退回上一步|恢复上一步|取消上一步|还原上一步)(?:一下|刚才的|上一条|上一步|这一步|上个|最后一次|上一次|这个|刚刚的)?(?:语音识别|语音|命令|操作|指令|设置|截图)?[。!！, ]*',correct(text)))

def explicit(t,code,matched):
    if len(t)>50 or re.search(r'聊天|如果|无法|例如|听到|识别|说了|说的|说一下|刚刚|让我|他说|怎么|已经|好像|刚才|为什么|有没有|是否|能否|对吗|是吗|了吗|未能|完成了|执行了|刚才|没有|别|不要|取消|不用|或是|或者|以后|等会|一会儿|之前|总是|每次|[?？]|并且|然后|再把|先.+再|示例|举例|操作方法|测试一下|也许|可能|是在|是不是|无法|没法|我在|正在|现在是|设置了|设成了|不|建议|想知道',t):
        return False
    if isinstance(code,Setting):
        if code.command.startswith(('read ','measure ')):return True
        return bool(re.search('调|设置|设成|设为|设到|改|换|置为|定为|降到|升到|选择|采用|切|打开|关闭|启用|关掉|作为|设定|设在|请把|请将',t))
    if code=='I' or matched!={code}:return False
    if code in 'CDE' and re.search(r'波形图|截图|电平|电压|通道|量程|时基|设置|开启|打开|关闭|继续说|说话|继续看|继续做|继续写|播放|软件|电脑|程序|系统|手机|音乐|视频|录音|说|文件',t):
        return False
    if code=='C' and '继续' in t and not re.search('继续(?:运行|采集)|^继续[。!]*$',t):return False
    return True


def shortcut(t):
    """Exact, unambiguous requests also work while the 8B model is warming up."""
    t=re.sub(r'^(?:你好|喂)?[, ]*(?:示波器)?[, ]*(?:麻烦你|麻烦|请你|请|帮忙|帮我|给我|现在|把|将|来|一下)*','',t)
    t=re.sub(r'(?:一下|吧|谢谢|。|！|!|,|啦|了)+$','',t)
    patterns={
       'A':'取样截图|截图|保存截图|截屏|保存屏幕|保存当前画面|保存波形图|抓屏|拍张照|截屏保存|拍照|保存这张图|截下一张图',
       'B':'刷新|刷新屏幕|刷新画面|刷新预览|更新预览|更新屏幕',
       'C':'运行|开始采集|开始运行|继续采集|继续运行|恢复运行|恢复采集|启动采集',
       'D':'停止|暂停|暂停采集|停止采集|停止运行|暂停运行|停一下|冻结波形|波形定住|冻结画面',
       'E':'单次采集|单次触发|单次|采集一次|抓一次波形|触发一次',
       'F':'(?:增大|调大|加大)时基(?:一档)?|时基(?:调大|增大|加大|增加)(?:一档)?',
       'G':'(?:减小|调小|缩小)时基(?:一档)?|时基(?:减小|调小|缩小|降低)(?:一档)?',
       'H':'(?:关闭|关掉|停止)(?:麦克风|转写|监听|语音|语音识别)',
       'I':'自动设置|自动调整|自动设置波形|自动调节'}
    for code,pattern in patterns.items():
        if re.fullmatch(pattern,t):return code
    matches=list(CH.finditer(t))
    if len(matches)==1:
        ch=matches[0]
        i=int(number(ch[1] or ch[2]))
        rest=t[:ch.start()].removesuffix('第')+t[ch.end():]
        if rest in ('打开','开启','显示','启用','接通','开'):return chr(74+(i-1)*2)
        if rest in ('关闭','关掉','关','隐藏','禁用'):return chr(75+(i-1)*2)
    return None