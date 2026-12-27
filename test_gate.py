import unittest
from gate import Gate

class Safety(unittest.TestCase):
    def setUp(self):
        self.g=Gate()
        self.g.video(10,b'jpeg')
        self.g.feedback=10
        self.g.graph=True
        self.q=dict(action='arm',image=self.g.frame)
        self.owner=self.g.control(10,self.q)['id']
    def drive(self,now=10.01,n=1):
        return self.g.control(now,dict(action='drive',number=n,id=self.owner,image=self.g.frame,keys=[1,1,8]))
    def test_timeout(self):
        self.assertTrue(self.drive()['active'])
        self.assertEqual(self.g.output(10.08)[0],.08)
        self.assertEqual(self.g.output(10.32)[0],.08)
        self.g.feedback=10.35
        self.assertEqual(self.g.output(10.409)[0],.08)
        self.assertEqual(self.g.misses,0)
        for i in range(10):
            t=10.42+i*.30
            self.g.feedback=t
            self.g.video(t,b'new')
            self.assertEqual(self.g.output(t),(0,0))
            self.assertEqual(bool(self.g.owner),i<9)
    def test_pause_requires_neutral_ack(self):
        self.drive(10.0)
        self.g.feedback=10.4
        self.g.video(10.4,b'new')
        r=self.drive(10.4,2)
        self.assertTrue(r['active'])
        self.assertEqual(r['misses'],1)
        for i in range(3,15):
            self.assertEqual(self.drive(10.41,i)['misses'],1)
        self.assertEqual(self.g.output(10.42),(0,0))
        q=dict(action='drive',number=15,id=self.owner,image=self.g.frame,keys=[0,0,8],resume=r['resume'])
        self.assertEqual(self.g.control(10.43,q)['misses'],0)
        self.assertEqual(self.g.output(10.44),(0,0))
        self.drive(10.45,16)
        self.assertEqual(self.g.output(10.46)[0],.08)
        self.g.feedback=10.87
        self.g.video(10.87,b'new')
        self.assertEqual(self.drive(10.87,17)['misses'],1)
        q.update(number=18,image=self.g.frame)
        self.assertEqual(self.g.control(10.88,q)['misses'],1)
    def test_feedback_loss_locks(self):
        self.drive()
        self.g.output(10.36)
        self.assertFalse(self.g.owner)
    def test_exclusive_stop(self):
        self.assertTrue(self.g.control(10.01,self.q)['busy'])
        self.drive()
        self.g.control(10.02,{'action':'stop'})
        self.assertFalse(self.drive(10.03,2)['active'])
    def test_graph(self):
        self.drive()
        self.g.graph=False
        self.assertEqual(self.g.output(10.02),(0,0))
    def test_stale(self):
        self.drive(10.33)
        self.g.feedback=10.40
        self.g.video(10.40,b'jpeg')
        self.assertEqual(self.g.output(10.599)[0],.08)
        self.assertEqual(self.g.output(10.601),(0,0))
    def test_old_frame(self):
        self.g.control(10,{'action':'stop'})
        self.g.video(11,b'jpeg')
        self.g.feedback=11
        self.assertNotIn('id',self.g.control(11,self.q))
    def test_late_frame_reason(self):
        self.drive(10.23)
        self.g.feedback=10.3
        self.assertEqual(self.drive(10.549,2)['reason'],'')
        self.assertEqual(self.drive(10.551,3)['reason'],'frame')
        self.assertTrue(self.g.owner)
    def test_missing_heartbeat_reason(self):
        self.drive(10.01)
        self.g.video(10.22,b'jpeg')
        self.g.feedback=10.22
        self.assertEqual(self.drive(10.41,2)['reason'],'heartbeat')
    def test_delayed_motion_after_stop(self):
        self.drive()
        self.g.feedback=10.3
        self.g.video(10.3,b'new')
        r=self.drive(10.42,2)
        self.assertEqual(r['misses'],1)
        self.assertTrue(r['resume'])
        self.assertEqual(self.g.output(10.43),(0,0))
    def test_overtaken_request_cannot_lock_or_refresh(self):
        old=self.g.frame
        self.drive(10.10,1)
        self.g.feedback=10.22
        self.g.video(10.22,b'new')
        self.drive(10.23,3)
        late=dict(action='drive',id=self.owner,image=old,number=2,keys=[-1,0,5])
        self.assertTrue(self.g.control(10.31,late)['active'])
        self.assertEqual(self.g.output(10.32)[0],.08)
        self.g.feedback=10.53
        self.assertEqual(self.g.output(10.54)[0],.08)
        self.assertEqual(self.g.output(10.59)[0],.08)
        self.assertEqual(self.g.output(10.64),(0,0))

    def test_partial_turn_and_stop(self):
        q=dict(action='drive',number=1,id=self.owner,image=self.g.frame,keys=[1,-1,8,6])
        self.g.control(10.01,q)
        v,w=self.g.output(10.05)
        self.assertEqual(v,.08)
        self.assertLess(w,0)
        self.g.control(10.06,dict(q,number=2,keys=[0,0,8]))
        self.assertEqual(self.g.output(10.07),(0,0))
