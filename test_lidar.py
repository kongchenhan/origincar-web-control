import math
import unittest
from types import SimpleNamespace as NS
from drive_lidar import ScanBuffer


class ScanTests(unittest.TestCase):
    def test_scan_buffer(self):
        b = ScanBuffer()
        scan = NS(angle_min=0, angle_increment=.1, range_min=.1, range_max=5,
                  ranges=[0, math.inf, math.nan, .09, 1.23, 6])
        self.assertFalse(b.snapshot(1))
        b.scan(scan, 1)
        self.assertIsNone(b.snapshot(1)['pose'])
        self.assertEqual(b.snapshot(1)['frames'][0][-1], [0,0,0,0,1230,0])
        b.pose(2, 1, 0, 1.1)
        b.scan(scan, 1.12)
        b.pose(3, 1, math.pi/2, 1.2)
        data = b.snapshot(1.21)
        self.assertEqual(len(data['frames']), 1)
        self.assertEqual(data['frames'][0][1], (2,1,0))
        self.assertEqual(data['pose'], (3,1,math.pi/2))
        b.scan(scan, 1.6)
        self.assertIsNone(b.snapshot(1.61)['pose'])
        self.assertEqual(len(b.snapshot(1.61)['frames']), 1)
        self.assertFalse(b.snapshot(2.61))
