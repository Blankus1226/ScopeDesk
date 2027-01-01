"""Offline regression checks. Run with python -m unittest test_ai."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading, json, unittest
from intent import Engine,endpoint,WAKE,candidates,CUSTOM,blocked,choose_device
from speech_panel import Assistant

class FakeEndpoint(BaseHTTPRequestHandler):
    def do_POST(self):
        q=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.calls.append((self.path,q))
        response=json.dumps({'choices':[{'message':{'content':self.server.reply}}]}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(response)
    def log_message(self,*args): pass

class SafetyChecks(unittest.TestCase):
    def test_api(self):
        endpoint_server=HTTPServer(('127.0.0.1',0),FakeEndpoint)
        endpoint_server.calls=[]
        threading.Thread(target=endpoint_server.serve_forever,daemon=True).start()
        self.addCleanup(endpoint_server.server_close)
        self.addCleanup(endpoint_server.shutdown)
        e=Engine()
        self.addCleanup(e.close)
        cfg=(CUSTOM,'http://127.0.0.1:%d/v1'%endpoint_server.server_port,'mock-model','')
        endpoint_server.reply='截图保存'
        self.assertEqual(e.infer('示波器帮我截个图',cfg),'A')
        path,q=endpoint_server.calls[0]
        self.assertEqual(path,'/v1/chat/completions')
        self.assertEqual(q['model'],'mock-model')
        self.assertNotIn('grammar',q)
        self.assertNotIn('audio',q)
        self.assertEqual(e.infer('示波器不用截图',cfg),'Z')
        self.assertEqual(len(endpoint_server.calls),1)
        for invalid in ('*RST',':TRIG:RUN','执行脚本','关闭通道1'):
            endpoint_server.reply=invalid
            self.assertEqual(e.infer('示波器请截图',cfg),'Z')
        endpoint_server.reply='打开通道3'
        self.assertEqual(e.infer('示波器打开二号通道',cfg),'Z')
        self.assertEqual(e.infer('示波器打开通道3',cfg),'N')
        self.assertEqual(e.infer('示波器打开通道3关闭通道4',cfg),'Z')
        system=q['messages'][0]['content']
        self.assertIn('SDS824X HD',system)
        self.assertEqual(len(q['messages']),2)
        endpoint_server.reply='关闭通道2'
        self.assertEqual(e.infer('把它关掉',cfg),'Z')
        self.assertEqual(e.infer('把它关掉',cfg,[('打开通道二','打开通道2')]),'M')
        self.assertEqual(len(endpoint_server.calls[-1][1]['messages']),4)
        self.assertEqual(e.infer('把它关掉',cfg),'Z')
        self.assertEqual(len(endpoint_server.calls[-1][1]['messages']),2)
        with self.assertRaises(ValueError):endpoint('http://example.com/v1')
    def test_history(self):
        ui=Assistant.__new__(Assistant)
        ui.keep=False
        ui.history=[['1','语音','打开通道2','打开通道 2 · 待确认'],['0','文字','截图','已提交 · 截图保存']]
        ui.rounds=1
        self.assertEqual(ui.context(),())
        ui.keep=True
        self.assertEqual(ui.context(),(('打开通道2','打开通道2'),))
        ui.rounds=2
        self.assertEqual(ui.context()[0],('截图','截图保存'))
    def test_gate(self):
        for text in ('不要截图','如何运行','先截图再停止','我不是让你停止','能否暂停','打开通道一然后关闭通道二'):
            self.assertTrue(blocked(text))
        for text in ('帮我截个图','这张图好看','刚才好像有人说示波器'):
            self.assertFalse(WAKE.match(text))
        for text,code in [('试播器帮我截图','A'),('制播器打开通道2。','L'),('示波器帮我把三号通道关掉','O'),
                          ('示波器打开一下通道二','L'),('示波器停止运行','D'),('示波器停止菜机','D')]:
            self.assertTrue(WAKE.match(text))
            self.assertEqual(candidates(text),{code})
    def test_device_choice(self):
        listing='''Available devices:
  Vulkan0: Intel(R) RaptorLake-S Mobile Graphics Controller (8044 MiB, 7385 MiB free)
  Vulkan1: NVIDIA GeForce RTX 4060 Laptop GPU (7956 MiB, 7188 MiB free)'''
        self.assertEqual(choose_device(listing)[0],'Vulkan1')
        self.assertEqual(choose_device(listing,'Vulkan0'),('Vulkan0','Intel(R) RaptorLake-S Mobile Graphics Controller (8044 MiB, 7385 MiB free)'))
        self.assertEqual(choose_device(listing,'cpu'),('none','CPU'))
        self.assertEqual(choose_device('','auto'),('none','CPU'))
if __name__=='__main__':
    unittest.main()
