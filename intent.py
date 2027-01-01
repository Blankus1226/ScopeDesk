"""Translate one utterance to a closed set of operations. No generated SCPI is accepted."""
import sys, json, os, re, secrets, socket, subprocess, time, threading
from pathlib import Path
from urllib import request, error
from urllib.parse import urlsplit

def _root():
    """Directory holding prompts, preferences and optional local AI assets."""
    home=os.environ.get('SCOPEDESK_HOME')
    if home:return Path(home).expanduser().resolve()
    if getattr(sys,'frozen',False):
        exe_dir=Path(sys.executable).resolve().parent
        if (exe_dir/'SDS824X_HD.md').exists():return exe_dir
        legacy=exe_dir.parents[1] if len(exe_dir.parents)>1 else exe_dir
        if (legacy/'SDS824X_HD.md').exists():return legacy
        return exe_dir
    return Path(__file__).resolve().parent

ROOT=_root()
AI=Path(os.environ.get('SCOPEDESK_AI_DIR',str(ROOT/'local-ai')))
LLAMA_SERVER=Path(os.environ.get('SCOPEDESK_LLAMA_SERVER',str(AI/'llama'/'llama-server.exe')))
RULES='本地规则（不调用模型）'
LARGE='本机 · llama.cpp'
CUSTOM='OpenAI 兼容接口'
LOCAL=(LARGE,'','','')
MODELS={LARGE:(os.environ.get('SCOPEDESK_LOCAL_MODEL','Qwen3-8B-Q4_K_M.gguf'),
               os.environ.get('SCOPEDESK_LOCAL_ALIAS','Qwen3-8B'))}
ACTIONS={'A':('截图保存','save'), 'B':('刷新仪器画面','refresh'),
         'C':('运行采集',':TRIG:RUN'),'D':('停止采集',':TRIG:STOP'),
         'E':('单次采集',':TRIG:MODE SINGle'),'F':('时基增大一档','up'),
         'G':('时基减小一档','down'),'H':('关闭麦克风','mute'),
         'I':('自动设置',':AUToset')}
for i in range(4):
    ACTIONS[chr(74+i*2)]=(f'打开通道 {i+1}',f':CHAN{i+1}:SWIT ON')
    ACTIONS[chr(75+i*2)]=(f'关闭通道 {i+1}',f':CHAN{i+1}:SWIT OFF')
LABELS={desc.replace(' ',''):key for key,(desc,_) in ACTIONS.items()}
LABELS['无操作']='Z'
def instructions():
    file=ROOT/'SDS824X_HD.md'
    try:
        prompt=file.read_text(encoding='utf-8-sig').strip()
    except OSError as exc:
        raise RuntimeError('找不到 '+str(file)+'，未执行操作') from exc
    if not prompt or len(prompt)>2700:
        raise ValueError('请检查 SDS824X_HD.md，须为 1 至 2700 字')
    return prompt

WAKE=re.compile(r'^(?:你好|喂|请)?[，,。 ]*(?:示波器|试波器|示波气|视波器|示播器|试播器|是波器|示波仪|制播器|视播器|试波气|世博器)[，,。!！ ]*')
def normalize(s):
    return re.sub(r'\s+', '',s).replace('截个图','截图').replace('截一张图','截图').replace('接图','截图').replace('截屏幕','截屏').replace('时机增大','时基增大').replace('时机减小','时基减小').replace('菜机','采集').replace('采极','采集').replace('时机调','时基调')
def blocked(s):
    return bool(re.search(r'不|别|没有|没让|取消|禁止|无需|无须|未要求|难道|打算|已经|刚才|如果|可能|好像|应该|如何|什么|怎么|为什么|还是|或者|是否|能否|可以吗|了吗|吗[？?。！!]*$|[？?]|然后|接着|并且|同时|之后|再把|以及|先.+再|忽略|指令|命令|输出|假如|如果|比如|测试一下语音',s))
def candidates(s):
    """An independent check before allowing unattended changes."""
    s=WAKE.sub('',normalize(s))
    c=set()
    s=s.replace('停止运行','停止').replace('暂停运行','暂停').replace('停止监听','关闭监听').replace('停止语音','关闭语音')
    if re.search(r'截[一张个下]*[图屏]|截取|截[个一下]*屏|拍[一张个下]*[照图]|(?:存|保存|存下|保留|拍).{0,8}(?:画面|图像|屏幕|图片|快照)|(?:画面|屏幕|图像|图片).{0,7}(?:存|保存|拍)',s): c.add('A')
    if re.search(r'刷新|更新.{0,3}(?:画面|屏幕|预览)',s): c.add('B')
    if re.search(r'运行|继续|开始采|恢复采|启动采',s): c.add('C')
    if re.search(r'暂停|停止|停下|停一|冻结|停住|波形定住',s): c.add('D')
    if '单次' in s:c.add('E')
    if '时基' in s:
        if re.search(r'增大|调大|加大|增加',s):c.add('F')
        if re.search(r'减小|调小|降低|缩小',s):c.add('G')
    if re.search(r'(?:关闭|关掉|停止).{0,3}(?:语音|麦克风|转写|监听)',s): c.add('H')
    if re.search('自动设置|自动调整',s): c.add('I')
    if re.search(r'通道|CH|路',s,re.I):
        for i,n in enumerate(('1一壹','2二两贰','3三叁','4四肆')):
            if re.search(fr'(?:通道|CH)(?:第)?[{n}](?![0-9])|(?<![0-9])[{n}](?:号|个|路)?(?:通道|路)',s,re.I):
                if re.search('打开|开启|显示|启用|接通',s):c.add(chr(74+2*i))
                if re.search('关闭|关掉|隐藏|禁用|关了',s):c.add(chr(75+2*i))
    return c

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):
        return None

def endpoint(base):
    url=base.strip().rstrip('/')
    parts=urlsplit(url)
    if not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError('请填写兼容接口的基础地址，例如 http://127.0.0.1:11434/v1')
    if parts.scheme!='https' and not (parts.scheme=='http' and parts.hostname in ('127.0.0.1','localhost','::1')):
        raise ValueError('非本机接口请使用 HTTPS')
    return url if url.endswith('/chat/completions') else url+'/chat/completions'

def call(url,token,payload=None,timeout=25):
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode('utf8')
    req=request.Request(url,data=data,headers=headers)
    opener=request.build_opener(request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=timeout) as r:
        return json.loads(r.read(256000))

def choose_device(listing, wanted=''):
    """Pick a Vulkan device, preferring a discrete NVIDIA/AMD GPU over integrated graphics."""
    wanted=(wanted or '').strip()
    if wanted.lower()=='auto':wanted=''
    if wanted:
        if wanted.lower() in ('none','cpu'):return 'none','CPU'
        found=re.search(r'^\s*'+re.escape(wanted)+r':\s*([^\r\n]+)',listing,re.I|re.M)
        return wanted,found.group(1).strip() if found else wanted
    devices=re.findall(r'(Vulkan\d+):\s*([^\r\n]+)',listing,re.I)
    if not devices:return 'none','CPU'
    preferred=next((d for d in devices if re.search(r'NVIDIA|GeForce|RTX|GTX|AMD|Radeon|\bArc\b',d[1],re.I)),devices[0])
    return preferred[0],preferred[1].strip()

class Engine:
    def __init__(self):
        self.proc=None
        self.lock=threading.Lock()
        self.closed=False
        self.url=''
        self.key=secrets.token_hex(20)
        self.device=''
        self.mode=''
    def start(self,mode=LARGE,window=3072):
        with self.lock:
            if self.closed:raise RuntimeError('服务已关闭')
            if self.proc and self.proc.poll() is None and self.url and self.mode==mode and self.window==window:return
            self.stop()
            self.mode=mode
            self.window=window
            weights,alias=MODELS[mode]
            exe=LLAMA_SERVER
            if not exe.is_file():
                raise RuntimeError('未找到本地 llama.cpp 服务：'+str(exe)+'。请在「模型设置」改用 OpenAI 兼容接口，或按 docs/AI_SETUP.md 准备本地模型。')
            model=Path(weights)
            if not model.is_absolute():model=AI/model
            if not model.is_file():
                raise RuntimeError('未找到本地模型文件：'+str(model)+'。请按 docs/AI_SETUP.md 准备模型，或改用 OpenAI 兼容接口。')
            kwargs=dict(cwd=AI,creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL)
            try:
                devices=subprocess.check_output([str(exe),'--list-devices'],stderr=subprocess.STDOUT,timeout=12,**kwargs).decode('utf8','replace')
            except (OSError,subprocess.SubprocessError) as exc:
                raise RuntimeError('无法读取本地 llama.cpp 设备列表：'+str(exc)) from exc
            device,self.device=choose_device(devices,os.environ.get('SCOPEDESK_VULKAN_DEVICE',''))
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
                port=str(sock.getsockname()[1])
            base='http://127.0.0.1:'+port
            threads=os.environ.get('SCOPEDESK_LLAMA_THREADS','4')
            if not re.fullmatch(r'[1-9]\d*',threads):threads='4'
            args=[str(exe),'-m',str(model),'--alias',alias,'--reasoning','off','--cache-ram','0','--port',port,'--host','127.0.0.1',
                  '--api-key',self.key,'--offline','--no-webui','--no-mmproj','-c',str(window),'-np','1',
                  '-t',threads,'--device',device,'-ngl','99' if device!='none' else '0']
            if self.closed:raise RuntimeError('服务已关闭')
            self.proc=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**kwargs)
            try:
                for _ in range(600):
                    if self.closed or self.proc.poll() is not None:break
                    try:
                        if call(base+'/health',self.key,timeout=1).get('status')=='ok':
                            self.url=base+'/v1'
                            return
                    except (OSError,ValueError): pass
                    time.sleep(.15)
                raise RuntimeError('本机模型启动失败，请检查 llama.cpp、模型文件和显存')
            except Exception:
                self.stop()
                raise
    def stop(self):
        proc=self.proc
        self.url=''
        if proc and proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=3)
    def close(self):
        self.closed=True
        self.stop()
    def infer(self,text,config=LOCAL,history=(),window=3072,state=None):
        s=normalize(text)
        if not s or len(s)>110 or blocked(s):return 'Z'
        mode,base,name,key=config
        local=mode in MODELS
        if not local and mode!=CUSTOM:raise RuntimeError('当前模式不调用模型')
        if local:
            self.start(mode,window)
            base,name,key=self.url,MODELS[mode][1],self.key
        msg=WAKE.sub('',s)
        if not msg:return 'Z'
        # History is explicit per request. No shared conversations or provider-side session IDs.
        from scope_voice import options
        from instrument import SPECS
        extra=options(msg)
        labels={**extra,'无操作':'Z'} if extra else LABELS
        system=instructions()
        if extra:
            system+='\n\n本轮专用候选表优先。只允许原样返回下列一个名称，忽略常规动作表。语义符合时选择对应操作，否则无操作。\n'
            for name,item in extra.items():
                spec=SPECS.get(item.command.split()[1])
                meaning = {'ui devices': '选择或切换示波器型号、通信层、通信方式，打开设备选择窗口',
                           'ui report': '把实验记录整理成报告，打开报告窗口'}.get(item.command, '本机实验助手')
                system+=name+'（'+(spec.group+'，'+'、'.join(spec.names) if spec else meaning)+'）\n'
            system+='无操作'
        if extra and local and state:
            snapshot=[]
            for k in [':TRIG:TYPE',':TRIG:EDGE:SOUR',':TIM:SCAL',*(f':CHAN{n}:SWIT' for n in range(1,5))]:
                if k in state and re.fullmatch('[A-Za-z0-9.+-]{1,20}',state[k]):
                    snapshot.append(SPECS[k].name+'='+SPECS[k].display(state[k]))
            system+='\n上一次仪器回读仅作术语参考，禁止补全缺失参数或追加操作。'+'，'.join(snapshot)
        messages=[{'role':'system','content':system}]
        retained=[]
        remaining=window-(1850 if extra else 1550)-len(msg)*3
        for query,answer in reversed(history):
            cost=3*(len(query)+len(answer))+24
            if cost>remaining:break
            remaining-=cost
            retained.insert(0,(query,answer))
        for query,answer in retained:
            messages.extend([{'role':'user','content':query},{'role':'assistant','content':answer}])
        messages.append({'role':'user','content':msg})
        payload={'model':name,'messages':messages,
                 'temperature':0,'max_tokens':56 if local else 128,'stream':False}
        if local:
            payload['grammar']='root ::= '+' | '.join(json.dumps(x,ensure_ascii=False) for x in labels)
        try:
            resp=call(endpoint(base),key,payload,timeout=90 if local else 25)
            code=labels.get(resp['choices'][0]['message']['content'].strip().replace(' ',''),'Z')
        except error.HTTPError as e:
            raise RuntimeError('接口错误 HTTP '+str(e.code)+'，请检查地址、模型和密钥') from e
        except (KeyError,IndexError,ValueError,AttributeError,TypeError) as e:
            raise RuntimeError('接口未返回标准聊天结果') from e
        if extra:return code if code in extra.values() else 'Z'
        if code not in ACTIONS:return 'Z'
        matches=candidates(s)
        if len(matches)>1 or (matches and code not in matches):return 'Z'
        if code in 'JKLMNOPQ' and code not in matches:
            previous=retained[-1][1] if retained else ''
            previous_code=LABELS.get(previous,'Z')
            if (previous_code not in 'JKLMNOPQ' or ord(previous_code)//2!=ord(code)//2 or
                not re.search('它|刚才那|同一个|上一个|该通道|这个通道|刚才的',s)):
                return 'Z'
        return code
