"""USBTMC transport for the Siglent SDS824X HD using Microsoft's WinUSB."""
import struct
from contextlib import suppress
import libusb_package
import usb.util

class UsbTransport:
    def __init__(self, vid, pid):
        self.tag = 0
        self.dev = libusb_package.find(idVendor=vid, idProduct=pid)
        if self.dev is None:
            raise ConnectionError("未找到指定 USB 设备，请检查电源、USB 线和 WinUSB 驱动")
        try:
            usb.util.claim_interface(self.dev, 0)
        except Exception:
            self.close()
            raise

    def close(self):
        with suppress(Exception):
            usb.util.dispose_resources(self.dev)

    def _send(self, kind, size, data=b''):
        self.tag = self.tag % 255 + 1
        header = struct.pack('<BBBBIB3x', kind, self.tag, self.tag ^ 255, 0, size, int(kind == 1))
        msg = header + data + bytes(-len(data) % 4)
        if self.dev.write(1, msg, 2500) != len(msg):
            raise IOError("USB 写入不完整")

    def write(self, command):
        payload = (command.rstrip() + '\n').encode('ascii')
        self._send(1, len(payload), payload)

    def raw(self, command, timeout=3500):
        self.write(command)
        result = bytearray()
        while len(result) < 12 * 1024 * 1024:
            self._send(2, 1024 * 1024 - 12)
            packet = bytes(self.dev.read(0x81, 1024 * 1024, timeout))
            if len(packet) < 12:
                raise IOError("USBTMC 响应不完整")
            kind, tag, inv, _, size, flags = struct.unpack_from('<BBBBIB', packet)
            if (kind, tag, inv) != (2, self.tag, 255-self.tag) or size > len(packet)-12:
                raise IOError("USBTMC 数据包异常")
            result.extend(packet[12:12+size])
            if flags & 1:
                return bytes(result)
            if not size:
                break
        raise IOError("示波器返回数据异常")

    def query(self, command):
        return self.raw(command).decode('ascii').strip()


class Scope(UsbTransport):
    def __init__(self):
        from devices import DEFAULT, recognize
        super().__init__(DEFAULT.vid, DEFAULT.pid)
        try:
            self.identity = recognize(self.query('*IDN?'))
        except Exception:
            self.close()
            raise

    def settings(self):
        result = {}
        keys = [':TRIG:STAT', ':TRIG:MODE', ':TIM:SCAL', ':TRIG:TYPE']
        keys += [f':CHAN{i}:{key}' for i in range(1, 5) for key in ('SWIT','SCAL','COUP','OFFS')]
        for key in keys:
            result[key] = self.query(key+'?')
        if result[':TRIG:TYPE'].upper() == 'EDGE':
            for key in (':TRIG:EDGE:SOUR', ':TRIG:EDGE:SLOP', ':TRIG:EDGE:LEV'):
                result[key] = self.query(key+'?')
        return result

    def screen(self):
        data = self.raw(':PRINt? PNG', 8000)
        return validate_png(data)


def validate_png(data):
    from io import BytesIO
    from PIL import Image
    start = data.find(b'\x89PNG\r\n\x1a\n', 0, 128)
    end = data.rfind(b'\x00\x00\x00\x00IEND\xaeB\x60\x82')
    if start < 0 or end <= start:
        raise IOError("截图数据不完整，请重新截图")
    data = data[start:end+12]
    with Image.open(BytesIO(data)) as img:
        if img.size != (1024, 600):
            raise IOError("截图分辨率异常")
        img.verify()
    return data
