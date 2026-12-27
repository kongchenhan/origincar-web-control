import secrets
from collections import deque
from bridge import STOP_TIMEOUT, command

HEARTBEAT = .40
FRAME_LIMIT = .55
VIDEO_LIMIT = .60
RETRY = .30
MAX_MISSES = 10

class Gate:
    """All operations are serialized by the caller."""
    def __init__(self):
        self.frame=0
        self.jpeg=None
        self.frames=deque(maxlen=40)
        self.feedback=self.last=self.shown=-100
        self.graph=False
        self.stop()

    def video(self,t,jpeg):
        self.frame=secrets.randbits(48)+1
        self.jpeg=jpeg
        self.frames.append((self.frame,t))

    def stop(self,reason='locked'):
        self.reason=reason
        self.owner=''
        self.keys=[]
        self.seq=-1
        self.resume=None
        self.misses=0

    def pause(self,t,reason):
        if not self.resume:
            self.keys=[]
            self.reason=reason
            self.resume=secrets.token_urlsafe(16)
            self.started=self.last+HEARTBEAT if reason in ('heartbeat','neutral') else t
        if t<self.started:
            return
        if self.reason=='neutral':
            self.reason='heartbeat'
        # Count elapsed windows, never packets or ROS callbacks.
        self.misses=1+int((t-self.started+1e-9)/RETRY)
        if self.misses>=MAX_MISSES:
            self.stop(self.reason)

    def ready(self,t):
        return bool(self.graph and t-self.feedback<.35 and self.frames and t-self.frames[-1][1]<VIDEO_LIMIT)

    def output(self,t):
        if self.owner:
            if not self.graph or t-self.feedback>=.35:
                self.stop('source')
            elif self.resume:
                self.pause(t,self.reason)
            elif t>=self.last+HEARTBEAT:
                self.pause(t,'heartbeat')
            elif not self.ready(t) or t-self.shown>=VIDEO_LIMIT:
                self.pause(t,'frame')
        return command(self.keys,t-self.last) if self.owner else (0,0)

    def control(self,t,q):
        self.output(t)
        action=q.get('action')
        shown=next((s for i,s in reversed(self.frames) if q.get('image')==i),-100)
        valid=self.ready(t) and t-shown<FRAME_LIMIT
        if action=='stop':
            self.stop()
        elif action=='arm' and valid and not self.owner:
            self.reason=''
            self.owner=secrets.token_urlsafe(24)
            self.last,self.shown=t,shown
            return {'id':self.owner}
        elif action=='drive' and self.owner and self.owner==q.get('id'):
            n=q.get('number')
            # A newer request has already superseded older video and keys.
            # Ignoring a duplicate must never extend the heartbeat deadline.
            if type(n)!=int:
                self.stop()
            elif n>self.seq:
                self.seq=n
                keys=q.get('keys')
                if not valid:
                    self.pause(t,'frame')
                elif self.resume:
                    # Only a neutral command acknowledging this specific pause
                    # can restore the session. Queued movement stays discarded.
                    if (q.get('resume')==self.resume and isinstance(keys,list)
                            and len(keys)==3 and keys[:2]==[0,0]):
                        self.resume=None
                        self.misses=0
                        self.reason=''
                        self.last,self.shown=t,shown
                elif t-self.last>=STOP_TIMEOUT and command(self.keys,0)[0] and command(keys,0)[0]:
                    # The motor watchdog already stopped. Reject buffered motion
                    # until the browser acknowledges the stop with neutral input.
                    self.pause(t,'neutral')
                else:
                    self.keys=keys
                    self.last,self.shown=t,shown
        own=bool(self.owner and self.owner==q.get('id'))
        reason=self.reason
        if action=='arm' and not valid:
            reason='frame' if self.ready(t) else 'source'
        return dict(reason=reason,active=own,misses=self.misses if own else 0,
                    resume=self.resume if own else None,ready=self.ready(t),busy=bool(self.owner and not own))
