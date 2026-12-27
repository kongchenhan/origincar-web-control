import unittest, math
from bridge import command

class Drive(unittest.TestCase):
    def test_right_front_angle_after_serial_conversion(self):
        for speed in range(5,66):
            for direction in (-1,1):
                for turn in range(-23,19):
                    with self.subTest(speed=speed,direction=direction,turn=turn):
                        v,w=command([direction,(turn>0)-(turn<0),speed,abs(turn)],0)
                        # Cmd_Vel_Callback truncates both fields to signed milli-units.
                        vx,vz=int(v*1000)/1000,int(w*1000)/1000
                        self.assertEqual(vx,direction*speed/100)
                        if turn==0:
                            self.assertEqual(vz,0)
                            continue
                        radius=vx/vz
                        self.assertGreater(abs(radius),.350)
                        angle=math.degrees(math.atan(.144/(radius+.081)))
                        self.assertAlmostEqual(angle,turn,delta=.22 if turn==-23 else .10)
                        a=math.radians(angle)
                        self.assertTrue(-.49<=a<=.32)
                        pwm=1590+636.56*(-.628*a**3+1.269*a**2-1.772*a+.001)
                        self.assertTrue(800<=pwm<=2200)
    def test_command_valid_until_stop(self):
        self.assertEqual(command([1,0,10],.399)[0],.1)
    def test_speed_limit(self):
        for sign in (-1,1):
            self.assertEqual(command([sign,1,65],0)[0],sign*.65)
            self.assertEqual(command([sign,0,66],0),(0,0))
            self.assertEqual(command([sign,0,65],.40),(0,0))
    def test_stop(self):
        for keys,age in [([0,1,10],0),([1,0,10],.40),([1,0,66],0),([1,1,5],-.2),([2,0,8],0)]:
            self.assertEqual(command(keys,age),(0,0))

    def test_variable_steering(self):
        for sign in (-1,1):
            self.assertEqual(command([1,sign,8],0),command([1,sign,8,15],0))
        self.assertEqual(command([1,-1,8,24],0),(0,0))
        for bad in (19,-1,False,None,1.5,'3'):
            self.assertEqual(command([1,1,8,bad],0),(0,0))
        self.assertEqual(command([1,1,8,7],.40),(0,0))
        self.assertEqual(command([0,1,8,7],0),(0,0))
        self.assertEqual(command([1,1,8,0],0),(.08,0))
