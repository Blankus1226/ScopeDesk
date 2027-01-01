"""Identity probes only. Matching an ID never grants a generic device control access."""
from contextlib import closing
from dataclasses import dataclass
import re
import socket

USB = 'USB · WinUSB / USBTMC'
TCP = 'LAN · TCP / SCPI'
DEFAULT_MODEL = 'SDS824X HD'
CUSTOM = '自定义型号（仅识别）'


@dataclass(frozen=True)
class Connection:
    model: str = DEFAULT_MODEL
    transport: str = USB
    vid: int = 0xF4EC
    pid: int = 0x1017
    host: str = ''
    port: int = 5025

    def __post_init__(self):
        if not re.fullmatch(r'[\w .+/-]{1,64}', self.model) or not self.model.strip():
            raise ValueError('请输入 *IDN? 返回的型号字段')
        if self.transport not in PROBES:
            raise ValueError('未注册的通信层')
        if self.transport == USB and not (0 < self.vid <= 65535 and 0 <= self.pid <= 65535):
            raise ValueError('请检查 USB VID / PID')
        if self.transport == TCP and (not self.host.strip() or not 1 <= self.port <= 65535):
            raise ValueError('请填写主机地址及 1–65535 之间的端口')


def recognize(reply, model=DEFAULT_MODEL):
    """Parse the first two IDN fields. Do not return or display serial numbers."""
    fields = [field.strip() for field in reply.split(',')]
    if len(fields) < 2 or not fields[0] or not fields[1]:
        raise ValueError('设备标识格式错误，需要厂商、型号字段')
    vendor, actual = fields[:2]
    def norm(value):
        return ''.join(value.upper().split())
    if norm(model) == 'SDS824XHD':
        matches = vendor.upper().startswith('SIGLENT') and norm(actual) in ('SDS824XHD', 'SDS824X')
    else:
        matches = norm(actual) == norm(model)
    if not matches:
        raise ValueError('型号不符，实际识别到 ' + vendor[:48] + ' · ' + actual[:64])
    return vendor[:48] + ' · ' + actual[:64]


def probe_usb(config):
    from scope import UsbTransport
    with closing(UsbTransport(config.vid, config.pid)) as link:
        return link.query('*IDN?')


def probe_tcp(config):
    with socket.create_connection((config.host, config.port), timeout=4) as link:
        link.sendall(b'*IDN?\n')
        with link.makefile('rb') as reader:
            line = reader.readline(1025)
        if not line or len(line) > 1024:
            raise ValueError('设备标识为空或过长')
        return line.decode('ascii').strip()


# Extensions register one fixed identification query per transport.
PROBES = {USB: probe_usb, TCP: probe_tcp}
DEFAULT = Connection()


def identify(config):
    return recognize(PROBES[config.transport](config), config.model)


def show(app):
    from tkinter import ttk, StringVar
    from speech_panel import FG, GREEN, RED
    w = app.assistant.window('设备与通信  ·  F2', 520, 365)
    if not w:
        return
    p = app.p
    cfg = app.connection
    def line():
        r = app.frame(w)
        r.pack(fill='x', padx=p(22), pady=(p(10), 0))
        return r

    app.label(line(), '设备与通信', 18, FG, True).pack(side='left')
    fields = {}
    def field(name, value, options=()):
        row = line()
        app.label(row, name, 13, width=14, anchor='w').pack(side='left')
        var = StringVar(w, value)
        widget = (ttk.Combobox(row, values=options, state='readonly', textvariable=var,
                               font=app.font(13)) if options else
                  ttk.Entry(row, textvariable=var, style='Scope.TEntry', font=app.font(14)))
        widget.pack(side='left', fill='x', expand=True)
        fields[name] = widget
        return var

    profile = field('示波器', DEFAULT_MODEL if cfg.model == DEFAULT_MODEL and (cfg.transport == TCP or cfg == DEFAULT) else CUSTOM, (DEFAULT_MODEL, CUSTOM))
    model = field('预期型号', cfg.model)
    transport = field('通信层', cfg.transport, tuple(PROBES))
    first = field('VID / 主机', '')
    second = field('PID / 端口', '')
    info = app.label(line(), '', 12, wraplength=p(465), anchor='w', justify='left')
    info.pack(fill='x')
    def refresh(*_):
        custom = profile.get() == CUSTOM
        fields['预期型号'].configure(state='normal' if custom else 'disabled')
        if not custom:
            model.set(DEFAULT_MODEL)
        elif model.get() == DEFAULT_MODEL:
            model.set('')
        usb = transport.get() == USB
        first.set(f'{cfg.vid:04X}' if usb else cfg.host)
        second.set(f'{cfg.pid:04X}' if usb else str(cfg.port))
        if usb and not custom:
            first.set('F4EC')
            second.set('1017')
        for key in ('VID / 主机', 'PID / 端口'):
            fields[key].configure(state='disabled' if usb and not custom else 'normal')
        info.config(text=('默认连接支持完整控制。USB 标识使用十六进制。' if usb and not custom else
                    '仅发送 *IDN? 核对型号，随后断开。其他组合需自行适配控制指令。')
                    + '\n切换会断开原连接并清空撤回记录。选择仅本次有效。', fg=FG)
    profile.trace_add('write', refresh)
    transport.trace_add('write', refresh)
    refresh()

    def apply():
        if app.pending:
            info.config(text='有任务正在执行，请稍后重试。', fg=RED)
            return
        try:
            values = (dict(vid=int(first.get(), 16), pid=int(second.get(), 16))
                      if transport.get() == USB else
                      dict(host=first.get().strip(), port=int(second.get())))
            selected = Connection(model.get().strip(), transport.get(), **values)
            if profile.get() == CUSTOM and selected == DEFAULT:
                raise ValueError('默认设备请在示波器下拉框选择 SDS824X HD')
        except ValueError as exc:
            info.config(text='请检查连接参数。' + str(exc), fg=RED)
            return
        app.connection = selected
        w.done()
        app.request('connect')

    footer = line()
    app.button(footer, '恢复默认', lambda: (profile.set(DEFAULT_MODEL), transport.set(USB)),
               control=False).pack(side='left')
    app.button(footer, '应用并识别', apply, color=GREEN, control=False).pack(side='right')
