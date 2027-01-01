"""Offline SenseVoice + Silero VAD. No audio is written to disk."""
import sys, os, queue, threading
from pathlib import Path

def emit(event, data=''):
    print(event+' '+str(data).replace('\r',' ').replace('\n',' '),flush=True)

def main():
    import numpy as np
    import sherpa_onnx as so
    import sounddevice as sd
    base=Path(os.environ.get('SCOPEDESK_ASR_DIR',str(Path(__file__).resolve().parent/'local-ai')))
    missing=[name for name in ('model.int8.onnx','tokens.txt','silero_vad.onnx') if not (base/name).exists()]
    if missing:raise FileNotFoundError('缺少离线语音模型: '+', '.join(missing)+' ('+str(base)+')')
    os.chdir(base)
    cfg=so.VadModelConfig()
    cfg.sample_rate=16000
    cfg.silero_vad.model='silero_vad.onnx'
    cfg.silero_vad.threshold=.45
    cfg.silero_vad.min_silence_duration=.64
    cfg.silero_vad.min_speech_duration=.20
    cfg.silero_vad.max_speech_duration=13
    vad=so.VoiceActivityDetector(cfg,buffer_size_in_seconds=30)
    model=so.OfflineRecognizer.from_sense_voice('model.int8.onnx','tokens.txt',language='zh',use_itn=True,num_threads=3)
    def decode(samples):
        stream=model.create_stream()
        stream.accept_waveform(16000,samples)
        model.decode_stream(stream)
        return stream.result.text.strip()
    active=False
    last_partial=0
    def process(samples):
        nonlocal active,last_partial
        vad.accept_waveform(samples)
        if vad.is_speech_detected():
            if not active:
                active=True
                emit('SPEAK')
            last_partial+=len(samples)
            if last_partial>=16000 and len(vad.current_segment.samples)<16000*6:
                last_partial=0
                text=decode(vad.current_segment.samples)
                if text:emit('PART',text)
        while not vad.empty():
            segment=vad.front.samples
            vad.pop()
            text=decode(segment)
            emit('TEXT' if text else 'EMPTY',text)
            active=False
            last_partial=0
    if len(sys.argv)>1:
        import wave
        for fn in sys.argv[1:]:
            with wave.open(fn,'rb') as w:
                assert w.getframerate()==16000 and w.getnchannels()==1
                a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype('float32')/32768
                a=np.pad(a,(8000,16000))
                for i in range(0,len(a)-512,512):process(a[i:i+512])
        return
    stop=threading.Event()
    paused=threading.Event()
    reset=threading.Event()
    def monitor():
        for cmd in sys.stdin:
            if cmd.strip()=='pause':
                paused.set()
                reset.set()
            elif cmd.strip()=='resume':
                reset.set()
                paused.clear()
            else:break
        stop.set()
    threading.Thread(target=monitor,daemon=True).start()
    fifo=queue.Queue(maxsize=300)
    def callback(frames, count, timing, status):
        if paused.is_set():return
        try:fifo.put_nowait(frames[:,0].copy())
        except queue.Full:pass
    with sd.InputStream(samplerate=16000,channels=1,dtype='float32',blocksize=512,callback=callback) as mic:
        emit('READY',sd.query_devices(kind='input')['name'])
        count=0
        while not stop.is_set():
            try:samples=fifo.get(timeout=.25)
            except queue.Empty:
                if not mic.active: raise OSError('录音设备已断开')
                continue
            if reset.is_set():
                reset.clear()
                vad.reset()
                active=False
                last_partial=0
                while not fifo.empty():fifo.get_nowait()
            if paused.is_set():continue
            process(samples)
            count+=1
            if count%6==0:emit('LEVEL',min(100,int(np.sqrt(np.mean(samples**2))*1200)))
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8')
    try:main()
    except Exception as e:
        emit('ERR',str(e))
        sys.exit(1)
