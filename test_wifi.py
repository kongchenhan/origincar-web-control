import unittest
from wifi import low_latency

class Power(unittest.TestCase):
    def test_restore_on_failure(self):
        calls=[]
        def command(*args):
            calls.append(args)
            return 'Power save: on'
        with self.assertRaises(RuntimeError):
            with low_latency(command):
                self.assertEqual(calls[-1],('set','power_save','off'))
                raise RuntimeError()
        self.assertEqual(calls[-1],('set','power_save','on'))
    def test_leave_off(self):
        calls=[]
        with low_latency(lambda *args: calls.append(args) or 'Power save: off'):
            pass
        self.assertEqual(calls,[('get','power_save')])
