import threading, unittest
from gate import Gate
from native_camera import NativeCamera

class CameraTest(unittest.TestCase):
    def setUp(self):
        self.g=Gate()
        self.lock=threading.Lock()
        self.calls=[]
        self.cam=NativeCamera(self.g,self.lock,self.restart)
        self.cam.frame(1,b'old',1080)

    def restart(self,h):
        self.calls.append(h)
        self.assertFalse(self.g.frames)
        self.assertEqual(self.cam.switch(360),409)
        self.cam.frame(2,b'new',h)
        self.assertFalse(self.g.frames)

    def test_switch(self):
        self.assertEqual(self.cam.switch(1080),200)
        self.assertEqual(self.cam.switch(480),200)
        self.assertEqual(self.calls,[480])
        self.cam.frame(3,b'new',480)
        self.assertEqual(len(self.g.frames),1)

    def test_reject(self):
        for h in (True,540,0,'720',[],720.0):
            self.assertEqual(self.cam.switch(h),400)
        self.g.owner='busy'
        self.assertEqual(self.cam.switch(720),409)
        self.assertFalse(self.calls)
        self.assertTrue(self.g.frames)

    def test_restore(self):
        def fail(h):
            if h==720:
                raise OSError()
            self.restart(h)
        self.cam.restart=fail
        self.assertEqual(self.cam.switch(720),503)
        self.assertEqual(self.calls,[1080])
        self.assertFalse(self.cam.busy)
