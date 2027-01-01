"""Decide whether a complete utterance is an instrument request before any model or USB I/O."""
import re
from dataclasses import dataclass
from intent import WAKE, blocked, normalize, candidates
from lab import parse_lab
from scope_voice import direct,options
from terms import shortcut, parameter, is_undo, CH

@dataclass(frozen=True)
class Decision:
    kind: str
    value: object = None

OTHER = re.compile(
    r'微信|聊天记录|短信|电话|抖音|哔哩|电视|遥控器|游戏|股票|照片墙|相册|自拍|'
    r'歌曲|音乐|播放器|播放|电影|视频|直播间|音量|空调|风扇|台灯|窗帘|蓝牙|耳机|'
    r'手机|电脑|桌面壁纸|浏览器|网页|软件|程序|应用程序|进程|服务器|文件夹|压缩包|'
    r'相机|摄像头|打印机|洗衣机|微波炉|电饭锅|路由器|手表|交通|公交|地铁|公路|高速|道路|'
    r'车道|人行|隧道|消防|付款|支付|银行卡|收款|航班|检票|登机|出口|入口|'
    r'电源供应器|电源适配器|电池|充电器|万用表|电压表|信号发生器|函数发生器|逻辑分析仪|'
    r'心跳|心率|脉搏|呼吸|声波|音频|显卡|显示器|处理器|网络|路口|汽车|闹钟|键盘|鼠标|屏幕亮度|天气|吃饭|下班|上课|作业|期末|聊天|会议|问卷|采集(?:数据集|个人|用户|人员|图片|人脸|指纹)|'
    r'CPU|GPU|浏览器|Excel|Word|Windows|Chrome|YouTube|B站|QQ',re.I)
REPORT = re.compile(
    r'听说|我说|你说|他说|她说|说的是|说了|提到|写着|讨论|教学|假设|举例|比如|如果|'
    r'刚刚|上次|之前|昨天|刚才|明天|以前|已经|正在|我在|这是|这是个|完成了|'
    r'理解|意思|学习|原理|这张截图|这张屏幕截图|截图里|截图上|这幅图|真不错|很好看|再说|刚说|比如说|这句话|举个例子|说一句|开玩笑|教程|方法|功能|说明书|价格|多少钱|买了|能用|真好|真棒|很好|好看|漂亮|'
    r'发现|觉得|设置了|调到了|调成了|设置成了|开了|关了没|关闭了|打开了|设为了|尝试过|'
    r'记得|稍后|待会|等会|以后|稍等|等一下|等到|过一会|帮我写|帮我发|转发|发给|存到|'
    r'希望你能解释|能不能|为什么|的话|是否|啥意思|请解释|请教|教我|介绍|问一下怎么|'
    r'禁止|取消|不要|不用|无需|没让|莫要|不可|没必要|别再|还没|没想|停止说话|停止聊天|'
    r'“|”|「|」|[<>]|[;；]|然后|接着|顺便|并且|同时|再把|再给|再来|先.+再|或者|还有|以及')
SCOPE = re.compile(
    r'示波器|SDS8(?:24|04)|波形|触发|时基|采集|水平延|垂直|每格|量程|耦合|带宽|反相|'
    r'信源|电平|频率|周期|峰峰值|有效值|平均值|最大值|最小值|幅值|衰减|上升沿|下降沿|'
    r'截图|截屏|抓屏|屏幕|画面|预览|示波图|波形图|麦克风|听写|转写|语音识别|'
    r'自动设置|自动调整|通道[一二三四1-4]|毫伏|微伏|微秒|纳秒|毫秒|[0-9](?:mv|μs|ms|ns|us)',re.I)
REQUEST = re.compile(
    r'打开|开启|关掉|关闭|关上|开一下|关一下|停用|隐藏|显示|启用|接通|禁用|'
    r'开始|启动|运行|恢复|继续|停止|暂停|停下|冻结|定住|单次|抓取|'
    r'测|查询|查看|读取|读出|看一下|报一下|多少|多大|获取|'
    r'水平延时|上升沿触发|下降沿触发|自动触发|正常触发|时基|切到|设一下|设置成|调整|调节|调到|调为|调成|调大|调小|设置|设定|设为|设到|设成|设在|置为|换成|切换|改成|改为|'
    r'改到|增大|减小|缩小|加大|放大|减小|增加|降低|清零|归零|居中|选择|采用|改用|设一下|'
    r'截图|截屏|抓屏|截一|截下|拍一|拍张|存下|保存|留一|刷新|更新|关了|关掉')
MULTI = re.compile(
    r'(?:打开|关闭|切换|调整|设置|截图|截屏|停止|运行|暂停|刷新).{0,20}'
    r'(?:[，,、。]|并|和|再|跟|加上|接下来).{0,5}(?:打开|关闭|切换|调|设|截图|截屏|停止|运行|暂停|刷新|保存|测)')
READ = re.compile(r'频率|有效值|周期|峰峰值|量程|时基|触发电平|最大值|最小值|平均值|幅值')
REFERENCE = re.compile(r'(?:它|刚才那|同一个|上一个|该通道|这个通道|刚才的)')
CHANNEL = re.compile(r'(?:打开|关闭)通道[1234]$')

def screen(text,past=()):
    s=normalize(text)
    if not s or len(s)>110:return Decision('ignore')
    if is_undo(text):return Decision('undo')
    body=WAKE.sub('',s).strip('，,。！! ')
    if re.match(r'^(?:请把|把|请)?不发(?:电[平瓶屏频]|居中|斜率|模式|源)',body):
        return Decision('invalid','听到了“不发”，请重说「请把触发电平设为…」或「示波器，触发居中」')
    lab=parse_lab(body)
    if lab:return Decision('direct',lab)
    try:extra=direct(body)
    except (ValueError,OverflowError) as e:return Decision('invalid',str(e))
    if extra:return Decision('direct',extra)
    if re.search(r'和|并|以及|再调|又要|再设|再开|再关|也要|再测|加上|另一个|顺带|与|另加|跟着|、',body):return Decision('ignore')
    if not body or OTHER.search(body) or REPORT.search(body) or MULTI.search(body):
        return Decision('ignore')
    read_only=bool(READ.search(body) and re.search('多少|多大|测一下|查询|查看|读取',body)
                   and not re.search('打开|关闭|切换|调整|设|改|调|不|别|或|然后|并|截图|停|运行|刷新|给我写|开关',body))
    if blocked(s) and not read_only:return Decision('ignore')
    if not blocked(s) and options(body):return Decision('model')
    if not read_only and re.search(r'吗|为什么|怎样|怎样才能|如何|是啥|做什么|行不行|是不是|请问|能否|啥意思|比较|讲讲|解释|意思|举例|对吧|对不对|对吗|有没有',body):return Decision('ignore')
    # Preserve the established short commands, but never treat their occurrence in a sentence as a command.
    exact=shortcut(s)
    if exact:return Decision('direct',exact)
    if REFERENCE.search(body) and not CH.search(body):
        if past and CHANNEL.fullmatch(past[-1][1]) and re.fullmatch(
                r'(?:请|把|帮我|将|给我)*(?:打开|关掉|关闭|隐藏|启用)?(?:它|这个通道|该通道|上一个通道)(?:打开|关掉|关闭|隐藏|启用)?',body):
            return Decision('model')
        return Decision('ignore')
    if not (SCOPE.search(s) or CH.search(body)) or not REQUEST.search(body):
        return Decision('ignore')
    if len(candidates(s))>1 and not re.search('单次采集|停止运行|暂停运行|停止监听|停止语音',body):
        return Decision('ignore')
    try:
        setting=parameter(text)
    except (ValueError,OverflowError) as exc:
        return Decision('invalid',str(exc) if 'float' not in str(exc) else '数值不明确，请用数字和单位')
    if setting:
        if read_only and not setting.command.startswith(('measure ','read ')):return Decision('ignore')
        return Decision('direct',setting)
    if read_only or re.search(r'量程|触发电平|电压|毫伏|时基.{0,4}[0-9]|兆赫|光标|频谱|文件|录制|保存数据',body):
        return Decision('ignore')
    return Decision('model')