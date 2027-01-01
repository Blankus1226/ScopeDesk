"""Regression checks with a fake instrument and a queued UI."""
import queue
import unittest
from unittest.mock import Mock, patch

import desk
import devices
from intent import RULES
from terms import correct
from tests import test_commands, test_filter


class Instrument(test_commands.Fake):
    identity = "SIGLENT,SDS824X HD,MOCK,1"

    def __init__(self):
        super().__init__()
        self.values.update({":TRIG:STAT": "STOP", ":FUNC1:OPER": "FFT",
                            ":FUNC1:FFT:HCEN": "0"})
        self.writes = []

    def write(self, command):
        self.writes.append(command)
        # 自动设置后，时基可能碰巧与之前一致。
        if command != ":AUToset":
            super().write(command)

    def close(self):
        pass

    def screen(self):
        return b""

    def settings(self):
        return self.values.copy()


class Review(unittest.TestCase):
    def setUp(self):
        fixture = test_filter.FilterTests()
        fixture.setUp()
        self.panel = fixture.a
        self.panel.pref["mode"] = RULES
        app = self.panel.a = desk.App.__new__(desk.App)
        app.connected = True
        app.closing = False
        app.note = Mock()
        app.settings = {":TIM:SCAL": "0.001"}
        app.pending = []
        app.queued = set()
        app.tasks = queue.Queue()
        app.tasks.put(("connect", devices.DEFAULT))
        self.app = app
        self.device = Instrument()

    def submit(self, text):
        self.panel.root.after.reset_mock()
        self.panel.submit(correct(text), False)
        if self.panel.root.after.called:
            self.panel.root.after.call_args.args[1]()

    def drain(self):
        events = queue.Queue()
        self.app.tasks.put(("quit", ""))
        with patch.object(desk, "Scope", return_value=self.device), patch("time.sleep"):
            desk.worker(self.app.tasks, events)
        errors = [data for kind, data in events.queue if kind == "error"]
        self.assertEqual(errors, [])
        return self.device.writes

    def test_valid_range(self):
        self.submit("通道1量程调到200毫伏")
        self.drain()
        self.assertAlmostEqual(float(self.device.values[":CHAN1:SCAL"]), 0.2)

    def test_range_wording(self):
        self.submit("通道1量程调到0.01毫伏")
        self.submit("通道1量程调整至0.01毫伏")
        self.assertEqual(self.drain(), [], "两种说法都低于参数表下限，应拒绝写入")

    def test_frequency_prefix(self):
        self.submit("频谱中心频率设为1mHz")
        self.drain()
        actual = float(self.device.values[":FUNC1:FFT:HCEN"])
        self.assertIn(actual, (0.0, 0.001), "应拒绝不支持的单位或正确换算毫赫兹")

    def test_megahertz(self):
        self.submit("频谱中心频率设为1MHz")
        self.drain()
        self.assertEqual(float(self.device.values[":FUNC1:FFT:HCEN"]), 1e6)

    def test_worker_rejects_unvalidated_targets(self):
        self.app.request("voice", (1, "量程", ":CHAN1:SCAL 2.0E+03"))
        self.app.tasks.put(("set", ":TRIG:EDGE:LEV 2.0E+04"))
        self.assertEqual(self.drain(), [])

    def test_cancel_before_usb(self):
        self.submit("打开通道二")
        self.assertIn("voice", self.app.pending)
        self.panel.cancel()
        self.assertEqual(self.drain(), [], "提示取消后，尚未开始的命令仍被写入")

    def check_autoset(self, operation):
        self.app.request("voice", (1, "时基", "pro :TIM:SCAL 2.000000000E-03"))
        self.app.root = Mock()
        with patch("desk.messagebox.askokcancel", return_value=True) as confirm:
            self.app.request(*operation)
            if operation[0] == "set":
                confirm.assert_called_once()
        self.app.request("voice", (3, "撤回", "undo"))
        writes = self.drain()
        self.assertIn(":AUToset", writes)
        self.assertEqual(writes[writes.index(":AUToset") + 1:], [],
                         "自动设置后不应再恢复旧时基")

    def test_command_autoset(self):
        self.check_autoset(("voice", (2, "自动设置", ":AUToset")))

    def test_button_autoset(self):
        self.check_autoset(("set", ":AUToset"))

    def test_two_quick_steps(self):
        self.app.step(1)
        self.app.step(1)
        self.drain()
        self.assertAlmostEqual(float(self.device.values[":TIM:SCAL"]), 0.005,
                               msg="1 ms 连按两次加号应先到 2 ms，再到 5 ms")


if __name__ == "__main__":
    unittest.main(verbosity=2)
