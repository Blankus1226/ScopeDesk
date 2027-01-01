"""Release smoke test. Never opens a device, a microphone or a network socket."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image


def check():
    from devices import recognize
    from intent import instructions
    from scope_filter import screen
    from reports import export, Report, Record, FORMATS

    import libusb_package
    if libusb_package.get_libusb1_backend() is None:
        raise RuntimeError('无法加载 libusb')
    instructions()
    recognize('SIGLENT,SDS824X HD,TEST,1')
    if screen('打开实验报告').value.command != 'ui report':
        raise RuntimeError('报告指令不可用')
    with TemporaryDirectory() as tmp:
        png = BytesIO()
        Image.new('RGB', (1024, 600), '#172336').save(png, 'PNG')
        sample = Record('2027-01-01T00:00:00', 'CH1', (1, 1, 2, 0.7, 1, -1),
                        '测试', png.getvalue())
        dest = export(Report('离线自检', '', '', sample), Path(tmp), FORMATS)
        for suffix, _ in FORMATS.values():
            if not (dest / ('实验报告.' + suffix)).stat().st_size:
                raise RuntimeError('未生成 ' + suffix)
