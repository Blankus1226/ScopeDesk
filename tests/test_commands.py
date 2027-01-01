import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from terms import correct,parameter,shortcut,is_undo,Setting
from intent import normalize,blocked
from scope_actions import Actions
class Fake:
    def __init__(self):
        self.values={':TRIG:TYPE':'EDGE',':TRIG:EDGE:SOUR':'C1',':TRIG:EDGE:LEV':'1.500E-1',
                     ':CHAN1:SWIT':'ON',':CHAN2:SWIT':'OFF',':CHAN1:PROB':'1.00E+00',
                     ':TIM:SCAL':'1.00E-03',':CHAN1:SCAL':'1.00E+00'}
    def query(self,key):
        return self.values[key[:-1]]
    def write(self,cmd):
        k,v=cmd.split()
        self.values[k]=v

class CommandTests(unittest.TestCase):
    def test_terms(self):
        for words,expected in [
            ('把触发电瓶设置为200毫伏。',':TRIG:EDGE:LEV 2.00000000E-01'),
            ('出发电频调到负两百毫伏',':TRIG:EDGE:LEV -2.00000000E-01'),
            ('把触发电平设成零点二伏',':TRIG:EDGE:LEV 2.00000000E-01'),
            ('把触发电屏调到负0.2V',':TRIG:EDGE:LEV -2.00000000E-01'),
            ('时机调整到二百微秒',':TIM:SCAL 2.00000000E-04'),
            ('把时基设为1 ms',':TIM:SCAL 1.00000000E-03'),
            ('把时基调到50ns',':TIM:SCAL 5.00000000E-08'),
            ('把1号通道的量程设置为每格500毫伏',':CHAN1:SCAL 5.00000000E-01'),
            ('通道二电压偏移设为负一伏',':CHAN2:OFFS -1.00000000E+00'),
            ('触发源选择通道三',':TRIG:EDGE:SOUR C3'),('把触发设置为下降沿',':TRIG:EDGE:SLOP FALLing'),
            ('把通道四调成交流偶合',':CHAN4:COUP AC'),('CH1设为直流耦合',':CHAN1:COUP DC'),
            ('测一下通道1的频率','measure FREQ 1'),('测一下峰峰值','measure PKPK 0'),
            ('把水平延时设为2毫秒',':TIM:DEL 2.00000000E-03'),
            ('触发模式改为正常',':TRIG:MODE NORMal'),
            ('打开通道一的反相',':CHAN1:INV ON'),('打开通道2带宽限制',':CHAN2:BWL 20M')]:
            with self.subTest(words=words):self.assertEqual(parameter(words).command,expected)
    def test_typical_phrases(self):
        for text,code in [('取样截图','A'),('试播器帮我截个图。','A'),('打开通道二','L'),('把通道一关掉','K'),('停止采集','D'),('关掉第四路','Q'),('单次触发','E'),('继续运行','C'),('关闭麦克风','H'),('刷新一下','B')]:
            with self.subTest(text=text):self.assertEqual(shortcut(normalize(correct(text))),code)
        for t in ['撤回','撤回上一步','撤销上一条指令','示波器撤回','撤回语音识别']:
            self.assertTrue(is_undo(t),t)
    def test_stale_response(self):
        from speech_panel import Assistant
        from unittest.mock import Mock
        ui=Assistant.__new__(Assistant)
        ui.partial=False
        ui.original=Mock()
        ui.mic=None
        ui.generation=5
        ui.hint=Mock()
        ui.fill=Mock()
        ui.keep=False
        ticket=(4,['','','',''],'截图','save')
        ui.finished(ticket,True,'done')
        ui.fill.assert_not_called()
        ui.generation=4
        ui.finished(ticket,False,'error')
        ui.fill.assert_not_called()
        ui.finished(ticket,True,'done')
        ui.fill.assert_called_once_with('')
    def test_undo_after_manual_change(self):
        from scope_actions import Actions
        actions=Actions()
        s=Fake()
        actions.stack.append(('触发电平',':TRIG:EDGE:LEV','.100','.15',('C2',)))
        with self.assertRaises(ValueError):actions.undo(s)
        self.assertEqual(s.values[':TRIG:EDGE:LEV'],'1.500E-1')
    def test_errors(self):
        for text in ['触发电平设置为200','时基调到200毫伏','设置触发电平200毫秒','通道一设为负200毫伏','把一号通道和二号通道设为1毫伏','设置触发电平0.2伏然后截图','通道一设置100毫伏或200毫伏','时基设置成1','把触发电平提高200毫伏']:
            with self.subTest(text=text),self.assertRaises(ValueError):parameter(text)
    @patch('scope_actions.time.sleep')
    def test_guard(self,_):
        s=Fake()
        actions=Actions()
        a=parameter('触发电平设置为200毫伏')
        actions.perform(s,a.title,a.command)
        self.assertAlmostEqual(float(s.values[':TRIG:EDGE:LEV']),.2)
        actions.undo(s)
        self.assertAlmostEqual(float(s.values[':TRIG:EDGE:LEV']),.15)
        actions.perform(s,a.title,a.command)
        s.values[':TRIG:EDGE:LEV']='.25'
        with self.assertRaises(ValueError):actions.undo(s)
        self.assertEqual(s.values[':TRIG:EDGE:LEV'],'.25')
        with self.assertRaises(ValueError):actions.perform(s,'量程',':CHAN2:SCAL 0.1')
        with self.assertRaises(ValueError):actions.perform(s,'bad',':TRIG:EDGE:LEV 1;*RST')
        with TemporaryDirectory() as f:
            file=Path(f)/'test.png'
            file.write_bytes(b'abc')
            actions.capture(file)
            actions.undo(s)
            self.assertEqual((Path(f)/'已撤回'/'test.png').read_bytes(),b'abc')
if __name__=='__main__':unittest.main()
