"""Read one bounded WORD block, never stitch successive live traces."""
import math,struct,sys,tempfile
from pathlib import Path
from datetime import datetime
from lab import signature

def block(data):
    if not data.startswith(b'#') or data[1:2] not in [bytes([i]) for i in range(49,58)]:
        raise ValueError('波形数据块缺少长度')
    start=2+int(data[1:2])
    size=int(data[2:start])
    if size<=0 or len(data)<start+size:raise ValueError('波形数据不完整')
    return data[start:start+size]

def collect(s,ch):
    if ch=='0':ch=s.query(':MEAS:SIMP:SOUR?').upper().removeprefix('C')
    if ch not in ('1','2','3','4') or s.query(':CHAN'+ch+':SWIT?')!='ON':raise ValueError('请选择已开启的通道')
    if s.query(':ACQ:SEQ?')!='OFF':raise ValueError('请先关闭分段采集，避免导出错误帧')
    saved={k:s.query(':WAV:'+k+'?') for k in ['SOUR','WIDT','STAR','INT','POIN']}
    try:
        for k,v in [('SOUR','C'+ch),('WIDT','WORD'),('STAR','0'),('INT','1'),('POIN','0')]:
            if saved[k]!=v:s.write(':WAV:'+k+' '+v)
        def header():
            h=block(s.raw(':WAV:PRE?'))
            if len(h)<346 or not h.startswith(b'WAVEDESC') or struct.unpack_from('<h',h,344)[0]!=int(ch)-1:
                raise ValueError('波形头与通道不符')
            return h
        h=header()
        count=struct.unpack_from('<i',h,116)[0]
        gain,offset,div=struct.unpack_from('<fff',h,156)
        step=struct.unpack_from('<f',h,176)[0]
        probe=struct.unpack_from('<f',h,328)[0]
        if count<=0 or not all(math.isfinite(x) and x>0 for x in (step,probe,div,gain)) or not math.isfinite(offset):
            raise ValueError('波形头中的比例无效')
        # Keep a single USBTMC reply below 1 MiB even at large memory depths.
        stride=math.ceil(count/400000)
        n=count//stride
        s.write(f':WAV:INT {stride}')
        s.write(f':WAV:POIN {n}')
        for k,v in [('INT',str(stride)),('POIN',str(n)),('WIDT','WORD'),('STAR','0'),('SOUR','C'+ch)]:
            if s.query(':WAV:'+k+'?')!=v:raise ValueError('仪器未接受导出参数 '+k)
        data=block(s.raw(':WAV:DATA?',8000))
        check=header()
        if any(h[a:b]!=check[a:b] for a,b in [(116,120),(156,168),(172,188),(324,332)]):
            raise ValueError('导出时采样设置有变化，请重试')
        if len(data)!=2*n or sys.byteorder!='little':raise ValueError('波形长度或字节序不符')
    finally:
        for k,v in saved.items():s.write(':WAV:'+k+' '+v)
        if any(s.query(':WAV:'+k+'?')!=v for k,v in saved.items()):raise ValueError('请检查仪器波形传输参数')
    return ch,stride,h,data,step,gain,div,offset,probe

def export(scope,actions,folder,ch):
    ch,stride,h,data,dt,gain,div,offset,probe=collect(scope,ch)
    root=folder/'波形数据'
    dest=root/(datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_CH'+ch)
    samples=memoryview(data).cast('h')
    try:
        root.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            stage=Path(tmp)/'data'
            stage.mkdir()
            (stage/'WAVEDESC.bin').write_bytes(h)
            (stage/'WORD.bin').write_bytes(data)
            with (stage/'波形.csv').open('x',encoding='utf-8-sig',newline='') as f:
                f.write('采样序号,相对首点时间 (s),CH'+ch+' (V),ADC码\n')
                for i,code in enumerate(samples):
                    f.write(f'{i*stride},{i*stride*dt:.10g},{(code*gain/div-offset)*probe:.9g},{code}\n')
            stage.rename(dest)
        actions.stack.append(('波形数据','record',dest,signature(dest),()))
    except OSError as e:raise ValueError('波形保存失败 '+str(e))
    return f'已保存 CH{ch} · {len(samples)} 点 · 每 {stride} 点取 1 点 · 示波器截图 / 波形数据'