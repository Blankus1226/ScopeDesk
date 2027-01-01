import unittest,queue
from unittest.mock import Mock
from speech_panel import Assistant,TRANSCRIBE
from intent import LARGE, RULES
from terms import correct
from scope_filter import screen

class FilterTests(unittest.TestCase):
    def setUp(self):
        a=self.a=Assistant.__new__(Assistant)
        a.pref=dict(wake=True,mode=LARGE,base='',name='')
        a.keep=True
        a.history=[]
        a.rounds=4
        a.secret=''
        a.window_tokens=3072
        a.entered=a.generation=0
        a.draft=a.dialog=a.partial=a.thinking=a.closing=False
        a.suggested=None
        a.mic=Mock()
        a.jobs=queue.Queue()
        a.a=Mock(connected=True,closing=False,pending=[])
        a.root=Mock()
        a.root.grab_current.return_value=None
        a.original=Mock()
        a.hint=Mock()
        a.execute=Mock()
        a.engine=Mock(device='GPU')
        a.model_label=Mock()
        a.fill=Mock()
        a.last_execution=('',0)
    def test_ignore(self):
        for text in ('今天吃什么','帮我打开空调','请停止播放音乐','最近天气怎么样','我的心跳频率是多少',
                '请帮我把手机屏幕截图','请刷新一下网页','这个示波器挺好用','给我发一张截图到微信',
                '打开第二条支付通道','把通道二关掉是什么意思','这个波形很好看','看一下CPU频率',
                '你说的打开通道一是什么意思','不要截图','先截图再停止','示波器先别运行',
                '请问这台示波器多少钱','听说把触发电平改到200毫伏有用','先停止然后开始采集',
                '屏幕截图发给老师','把这张截图删掉','我正在采集数据','要不然就开始运行吧',
                '示波器打开通道二了吗','你知道怎么把时基调到一毫秒吗','假设我们打开通道一'):
            with self.subTest(text=text):
                self.a.transcript(text)
                self.a.fill.assert_called_with('')
                self.assertIsNone(self.a.suggested)
                self.assertTrue(self.a.jobs.empty())
                self.assertEqual(self.a.history,[])
        self.a.a.request.assert_not_called()
        self.a.root.after.assert_not_called()
    def test_positive(self):
        for text in ('帮我截个图','把通道二关闭','示波器单次采集','暂停采集','测一下频率','当前频率是多少？',
                '触发电瓶设置为200毫伏','把触发源改为通道二','调大时基','关闭语音','刷新','开始采集',
                '通道一量程调到100毫伏','帮我打开第二路','打开通道二','示波器，帮我截个图。'):
            with self.subTest(text=text):
                self.assertEqual(screen(correct(text)).kind,'direct')
    def test_conversation(self):
        a=self.a
        a.transcript('打开通道二')
        a.root.after.call_args.args[1]()
        op,(ticket,_,cmd)=a.a.request.call_args.args
        self.assertEqual((op,cmd),('voice',':CHAN2:SWIT ON'))
        a.finished(ticket,True,'已完成')
        a.fill.assert_called_with('')
        self.assertNotIn('打开通道二',a.original.config.call_args.kwargs['text'])
        a.transcript('今天不吃饭了')
        self.assertEqual(a.context(),(('打开通道二','打开通道2'),))
        self.assertEqual(screen('把它关掉',a.context()).kind,'model')
        self.assertEqual(screen('把它关掉').kind,'ignore')
        a.transcript('把它关掉')
        _,n,text,cfg,spoken,row,past,_=a.jobs.get_nowait()
        self.assertEqual(past,a.context())
        a.result('infer',n,text,cfg,spoken,row,'Z',.3)
        self.assertEqual(len(a.history),1)
        a.fill.assert_called_with('')
        self.assertEqual(a.a.request.call_count,1)
    def test_transcription_only(self):
        a=self.a
        a.pref['mode']=TRANSCRIBE
        a.transcript('你好')
        a.fill.assert_called_with('你好')
        a.a.request.assert_not_called()
    def test_draft_and_pending(self):
        a=self.a
        a.draft=True
        a.transcript('今天的天气')
        a.fill.assert_not_called()
        a.draft=False
        a.submit('截图',False)
        callback=a.root.after.call_args.args[1]
        a.transcript('不要截图')
        callback()
        a.a.request.assert_not_called()
        a.fill.assert_called_with('')
    def test_bad_parameters(self):
        a=self.a
        a.submit('触发电平设置为200',False)
        a.fill.assert_called_with('')
        a.a.request.assert_not_called()
        self.assertEqual(a.history,[])
        self.assertTrue(a.jobs.empty())
    def test_rules_mode(self):
        a=self.a
        a.pref['mode']=RULES
        a.transcript('停止采集')
        self.assertIsNotNone(a.suggested)
        self.assertTrue(a.jobs.empty())
        a.hint.reset_mock()
        a.transcript('我想做十六次平均采集')
        self.assertTrue(a.jobs.empty())
        self.assertTrue(any('需要模型解析' in str(call.args[0]) for call in a.hint.call_args_list))
if __name__=='__main__':unittest.main()
