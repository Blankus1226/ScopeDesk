import queue
import unittest
from unittest.mock import patch
from devices import Connection, DEFAULT, USB, TCP, recognize, identify
from desk import worker
from scope_filter import screen
from scope_voice import options


class Identification(unittest.TestCase):
    def test_id(self):
        self.assertEqual(DEFAULT, Connection('SDS824X HD', USB, 0xF4EC, 0x1017))
        self.assertEqual(recognize('Siglent Technologies,SDS824X HD,private,FW'),
                         'Siglent Technologies · SDS824X HD')
        for wrong in ['bad', 'SIGLENT,SDS824X Plus,private', 'other,MODEL,SDS824X HD']:
            with self.assertRaises(ValueError):
                recognize(wrong)

    def test_tcp(self):
        with patch('devices.socket.create_connection') as connect:
            link = connect.return_value.__enter__.return_value
            reader = link.makefile.return_value.__enter__.return_value
            reader.readline.return_value = b'example,model-1,private,fw\n'
            result = identify(Connection('MODEL-1', TCP, host='127.0.0.1'))
            self.assertEqual(result, 'example · model-1')
            link.sendall.assert_called_once_with(b'*IDN?\n')

    def test_probe_only(self):
        tasks, events = queue.Queue(), queue.Queue()
        tasks.put(('connect', Connection('Example')))
        tasks.put(('set', ':TRIG:RUN'))
        tasks.put(('quit', ''))
        with patch('desk.Scope') as scope, patch('scope.UsbTransport') as transport:
            link = transport.return_value
            link.query.return_value = 'Maker,Example,private,fw'
            worker(tasks, events)
            scope.assert_not_called()
            link.query.assert_called_once_with('*IDN?')
            link.close.assert_called_once()
            link.write.assert_not_called()
        self.assertIn(('identified', 'Maker · Example'), events.queue)

    def test_voice(self):
        for phrase, action in [('打开实验报告', 'ui report'), ('打开设备识别', 'ui devices')]:
            self.assertEqual(screen(phrase).value.command, action)
            self.assertEqual(screen('不要'+phrase).kind, 'ignore')
        for phrase in ('我想切换示波器型号', '把这次实验数据整理成一份报告'):
            self.assertEqual(screen(phrase).kind, 'model')
            self.assertEqual(len(options(phrase)), 1)
