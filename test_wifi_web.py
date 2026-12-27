import unittest
from email.message import Message
from wifi_web import valid_host, valid_origin

class Access(unittest.TestCase):
    def test_current_address_and_local_name(self):
        for ip in ('192.168.10.3', '10.43.53.194'):
            for name in (ip, 'ubuntu.local'):
                h = Message()
                h['Host'] = name + ':9061'
                h['Origin'] = 'https://' + h['Host']
                self.assertTrue(valid_host(h, ip, 9061))
                self.assertTrue(valid_origin(h))
                h['Host'] = 'example.com:9061'
                self.assertFalse(valid_host(h, ip, 9061))

    def test_reject_old_address_and_cross_origin(self):
        h = Message()
        h['Host'] = '192.168.10.3:9061'
        self.assertFalse(valid_host(h, '10.43.53.194', 9061))
        for origin in ('http://192.168.10.3:9061','https://ubuntu.local:9061','null'):
            h['Origin'] = origin
            self.assertFalse(valid_origin(h))
            del h['Origin']
