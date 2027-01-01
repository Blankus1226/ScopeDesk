import unittest, tempfile, csv
from pathlib import Path
from unittest.mock import patch
from lab import *
from scope_filter import screen
from scope_actions import Actions
from terms import correct
import personal

class Fake:
    def __init__(self):
        self.mode='SIMPle'
        self.source='C1'
        self.enabled='OFF'
        self.empty=True
        self.fail=False
        self.st={':CHAN1:SWIT':'ON',':CHAN2:SWIT':'ON',':CHAN1:SCAL':'0.1',':CHAN2:SCAL':'0.1',
                 ':TIM:SCAL':'0.0005',':CHAN1:OFFS':'0',':CHAN1:COUP':'DC',':TRIG:MODE':'AUTO',
                 ':TRIG:STAT':'Arm',':TRIG:EDGE:SOUR':'C1',':TRIG:EDGE:LEV':'.10',':TRIG:TYPE':'EDGE'}
        self.data=dict(FREQ=1000,PER=.001,PKPK=.30,RMS=.212,MAX=.30,MIN=0)
    def settings(self):return dict(self.st)
    def query(self,q):
        if q==':MEAS:MODE?':return self.mode
        if q==':MEAS:SIMP:SOUR?':return self.source
        if q==':MEAS?':return self.enabled
        if q.startswith(':MEAS:SIMP:VAL? '):
            if self.empty:return 'The number of measurements is zero'
            k=q.split()[1]
            if k=='MIN' and self.fail:raise OSError('test fault')
            return str(self.data[k])
        return self.st[q[:-1]]
    def write(self,c):
        k,x=c.split()
        if k==':MEAS':self.enabled=x
        elif k==':MEAS:SIMP:SOUR':self.source=x
        elif k==':MEAS:SIMP:ITEM':self.empty=x.endswith('OFF')
        else:self.st[k]=x

@patch('time.sleep',lambda s:None)
class LabTests(unittest.TestCase):
    def test_intents(self):
        for text,cmd in [('请帮我记录这一组','record 0 0'),('保存这次实验数据','record 0 0'),
            ('示波器，分析一下波形','survey 0 0'),('分析通道二的波形','survey 2 0'),
            ('记录通道二的实验数据','record 2 0'),('播报读数','speak 0 0'),('对比上次','compare 0 0'),
            ('显示三个周期','cycles 0 3'),('显示10个周期','cycles 0 10'),('触发居中','middle 0 0'),
            ('把触发电平调到中间','middle 0 0')]:
            with self.subTest(text=text):self.assertEqual(screen(correct(text)).value.command,'lab '+cmd)
        for phrase in ['不要记录这一组','他说显示三个周期','会议记录','分析波形然后触发居中',
                       '显示11个周期','记录这一组还是截图','别播报读数','手机上显示三个周期','记录负一百毫伏']:
            self.assertIsNone(parse_lab(phrase))
    def test_temporary_measurement(self):
        s=Fake()
        for hidden in ['ON','OFF']:
            for empty in [True,False]:
                s.enabled=hidden;s.empty=empty
                self.assertEqual(scan(s,'2').channel,'CH2')
                self.assertEqual((s.source,s.enabled,s.empty),('C1',hidden,empty))
        s=Fake();s.fail=True
        with self.assertRaises(OSError):scan(s,'2')
        self.assertEqual((s.source,s.enabled,s.empty),('C1','OFF',True))
        s.mode='ADV'
        with self.assertRaises(ValueError):scan(s)
    def test_counter(self):
        s=Fake()
        s.data.update(FREQ='****',PER='****')
        s.st[':TRIG:FREQ']='1000'
        r=scan(s)
        self.assertTrue(r.counter)
        self.assertEqual(r.values['PER'],.001)
        self.assertIn('换算',r.recommend())
        s.st[':TRIG:STAT']='Stop'
        self.assertFalse(scan(s).counter)
        s.st[':TRIG:STAT']='Auto'
        s.st[':TRIG:EDGE:SOUR']='C2'
        self.assertIsNone(scan(s).values['FREQ'])
    def test_physics(self):
        s=Fake()
        r=scan(s)
        self.assertAlmostEqual(r.midpoint(),.15)
        self.assertAlmostEqual(r.framing(5)[0],.0005)
        self.assertEqual(r.framing(2)[1],2)
        self.assertEqual(delta(.3,.2),'+50.00%')
        self.assertEqual(delta(1,0),'—')
        s.data['PER']=.02
        with self.assertRaises(ValueError):scan(s).framing(3)
        s.data['PKPK']=1e37
        with self.assertRaises(ValueError):scan(s).midpoint()
        self.assertIsNone(numeric('****','FREQ'))
        self.assertIsNone(numeric('NaN','MAX'))
    def test_undo_tune(self):
        from queue import Queue
        s=Fake();a=Actions();q=Queue()
        for cmd,key in [('lab cycles 0 2',':TIM:SCAL'),('lab middle 0 0',':TRIG:EDGE:LEV')]:
            old=float(s.st[key])
            handle_lab(s,a,cmd,q,None)
            self.assertNotEqual(old,float(s.st[key]))
            a.undo(s)
            self.assertEqual(old,float(s.st[key]))
    def test_record(self):
        with tempfile.TemporaryDirectory() as d:
            r=scan(Fake())
            dest=save_record(Path(d),r,b'PNG')
            self.assertEqual((dest/'屏幕.png').read_bytes(),b'PNG')
            with (dest/'测量.csv').open(encoding='utf-8-sig') as f:
                rows=list(csv.reader(f))
                self.assertEqual(len(rows[1]),len(rows[0]))
                self.assertEqual(rows[1][2],'1000.0')
            with self.assertRaises(FileExistsError):save_record(Path(d),r,b'new')
            stack=[('实验记录','record',dest,signature(dest),())]
            (dest/'test.txt').write_text('added')
            with self.assertRaises(ValueError):undo_record(stack)
            (dest/'test.txt').unlink()
            undo_record(stack)
            self.assertTrue((dest.parent/'已撤回'/dest.name).exists())
    def test_shortcuts(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.json'
            personal.save({'留个底':'记录这一组'},path)
            self.assertEqual(personal.load(path)[personal.clean('留个底。')],'记录这一组')
            self.assertNotIn(personal.clean('不要留个底'),personal.load(path))
            for key in ['不要留个底','打开通道二','截图','关闭手机','撤回上一步']:
                with self.assertRaises(ValueError):personal.validate(key,'截图')
            with self.assertRaises(ValueError):personal.validate('给个信号','*RST')
if __name__=='__main__':unittest.main()
