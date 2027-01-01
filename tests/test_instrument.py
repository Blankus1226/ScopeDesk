import unittest
from unittest.mock import patch
from instrument import SPECS,MEAS
from scope_voice import options,LOCAL
from scope_filter import screen
from terms import correct
from instrument_view import scpi
from wave_data import block
from scope_actions import Actions
from intent import Engine

class InstrumentTests(unittest.TestCase):
    def test_all_controls(self):
        for key,s in SPECS.items():
            self.assertEqual(screen(correct('查询'+s.name)).value,s.setting(),key)
            for v in list(s.values) or ([s.example] if s.example else []):
                with self.subTest(key=key,v=v):
                    t=s.say(v)
                    self.assertEqual(screen(correct(t)).value,s.setting(v),t)
                    self.assertEqual(screen(correct('示波器，请把'+t+'。')).value,s.setting(v),t)
    def test_measurements(self):
        for ch in range(1,5):
            for code,(name,u) in MEAS.items():
                self.assertEqual(screen(correct(f'测量通道{ch}的{name}')).value.command,f'measure {code} {ch}')
            self.assertEqual(screen(f'导出通道{ch}波形数据').value.command,f'wave {ch}')
        for text,key in LOCAL.items():
            self.assertEqual(screen(correct(text)).value.command,'ui '+key,text)
    def test_reject(self):
        for t in ['现在不要打开光标','我看到有人调整了网格亮度','设置波形亮度为120%','通道一探头倍率设为负十倍',
                  '打开光标然后截图','打开通道1反相和带宽限制','我把手机背光亮度设置为百分之十',
                  '查询波形亮度并调到50%','设置采集方式为平均十六次然后停止','光标X1设为三伏',
                  '网格亮度设为0.5伏','采集方式设为平均99次','波形亮度设为百分之二十后停止采集']:
            self.assertIn(screen(correct(t)).kind,('invalid','ignore'),t)
        for invalid in ('*RST',':TRIG:STOP',':DISP:INT 10;*RST',':TIM:SCAL nan',':ACQ:TYPE NORMal;:RUN',':DISP:INT 600',':MEAS?;*RST'):
            with self.assertRaises(ValueError):scpi(invalid)
        self.assertEqual(scpi(':TIM:SCAL 1E-4'),screen('时基调到100微秒').value)
    def test_model_guard(self):
        e=Engine()
        t='我想做十六次平均采集'
        self.assertEqual(screen(t).kind,'model')
        self.assertEqual(next(iter(options(t).values())).command,'pro :ACQ:TYPE AVERage,16')
        with patch.object(e,'start'),patch('intent.call') as call:
            e.url='http://localhost:11999/v1'
            for name in ['*RST','采集方式平均64次','打开通道1','无操作','采集方式平均16次']:
                call.return_value={'choices':[{'message':{'content':name}}]}
                val=e.infer(t)
                self.assertEqual(val,options(t).get(name,'Z'))
                self.assertIn('采集方式平均16次',call.call_args.args[2]['grammar'])
                self.assertNotIn('打开通道1',call.call_args.args[2]['grammar'])
    def test_undo(self):
        class Scope:
            level='40'
            def query(self,k):return self.level
            def write(self,cmd):self.level=cmd.split()[1]
        s=Scope()
        a=Actions()
        with patch('instrument.time.sleep'):
            a.perform(s,'',screen('网格亮度调到百分之六十').value.command)
            self.assertEqual(s.level,'60')
            s.level='55'
            with self.assertRaises(ValueError):a.undo(s)
            s.level='60'
            a.undo(s)
            self.assertEqual(s.level,'40')
    def test_blocks(self):
        self.assertEqual(block(b'#3003abc\n'),b'abc')
        with self.assertRaises(ValueError):block(b'#9000000346short')
if __name__=='__main__':unittest.main()