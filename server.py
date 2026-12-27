import base64, hmac, json, signal, threading
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from time import monotonic
from math import atan2
from drive_lidar import ScanBuffer
from gate import Gate, VIDEO_LIMIT
from wifi import low_latency
from native_camera import NativeCamera, SIZES

from wifi_web import WifiServer, valid_host, valid_origin

port=9061
config=Path('/etc/origincar-drive')
username=(config/'username').read_bytes().strip() if (config/'username').exists() else b'driver'
auth=b'Basic '+base64.b64encode(username+b':'+(config/'password').read_bytes().strip())
page=Path('index.html').read_bytes()
scans=ScanBuffer()
g=Gate()
lock=threading.Lock()
camera=NativeCamera(g,lock)

class Web(BaseHTTPRequestHandler):
    disable_nagle_algorithm=True
    protocol_version='HTTP/1.1'
    def log_message(self,*args):
        pass
    def setup(self):
        self.request.settimeout(3)
        super().setup()

    def reply(self,code,data=b'',mime='text/plain',**headers):
        self.send_response(code)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        for k,v in headers.items():
            self.send_header(k.replace('_','-'),str(v))
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        if not self.server.active or not valid_host(self.headers,self.server.server_address[0],port):
            self.close_connection=True
            self.reply(403)
            return False
        if not hmac.compare_digest(self.headers.get('Authorization','').encode(),auth):
            self.close_connection=True
            self.reply(401,WWW_Authenticate='Basic realm="OriginCar"')
            return False
        return True

    def do_GET(self):
        if not self.allowed(): return
        if self.path=='/':
            self.reply(200,page,'text/html; charset=utf-8')
        elif self.path=='/frame':
            with lock:
                f=list(g.frames)
                data,idx=g.jpeg,g.frame
            if not f or monotonic()-f[-1][1]>=VIDEO_LIMIT:
                self.reply(503)
                return
            fps=round((len(f)-1)/max(.001,f[-1][1]-f[0][1]))
            self.reply(200,data,'image/jpeg',X_Frame=idx,X_Fps=fps)
        elif self.path=='/lidar':
            self.reply(200,json.dumps(scans.snapshot(monotonic()),separators=(',',':')).encode(),'application/json')
        elif self.path=='/status':
            with lock:
                now=monotonic()
                state=dict(ready=g.ready(now),graph=g.graph,locked=not bool(g.owner),
                           odom=now-g.feedback<.35,video=bool(g.frames and now-g.frames[-1][1]<VIDEO_LIMIT))
            self.reply(200,json.dumps(state).encode(),'application/json')
        else: self.reply(404)

    def do_POST(self):
        if not self.allowed(): return
        if (self.path not in ('/control','/resolution') or not valid_origin(self.headers)
            or self.headers.get('Content-Type')!='application/json' or 'Transfer-Encoding' in self.headers):
            self.close_connection=True
            self.reply(403)
            return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=512: raise ValueError()
            q=json.loads(self.rfile.read(size))
            if not isinstance(q,dict): raise ValueError()
        except ValueError:
            self.close_connection=True
            self.reply(400)
            return
        if self.path=='/resolution':
            result=camera.switch(q.get('height'),lambda: self.server.active)
            self.reply(result)
            return
        with lock:
            # A request may have been reading its body during a Wi-Fi change.
            if not self.server.active:
                self.close_connection=True
                return
            now=monotonic()
            if q.get('action')=='probe':
                shown=next((s for i,s in reversed(g.frames) if i==q.get('image')),None)
                response=dict(locked=not bool(g.owner),ready=g.ready(now),
                              age_ms=round((now-shown)*1000) if shown is not None else None)
            else:
                response=g.control(now,q)
        self.reply(200,json.dumps(response).encode(),'application/json')

def disconnect(listener):
    with lock:
        listener.active=False
        g.stop()

def Server():
    return WifiServer(config,port,Web,disconnect)

def video(msg):
    data=bytes(msg.data)
    if data.startswith(b'\xff\xd8'):
        # MJPEG baseline SOF: verify actual dimensions without decoding pixels.
        pos=data.find(b'\xff\xc0',2)
        if pos<0 or pos+9>len(data):
            return
        h=int.from_bytes(data[pos+5:pos+7],'big')
        w=int.from_bytes(data[pos+7:pos+9],'big')
        if SIZES.get(h)==w:
            camera.frame(monotonic(),data,h)

def odom(msg):
    now=monotonic()
    with lock: g.feedback=now
    p=msg.pose.pose
    q=p.orientation
    scans.pose(p.position.x,p.position.y,atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z)),now)

def main():
    import rclpy
    from geometry_msgs.msg import Twist
    from sensor_msgs.msg import Image, LaserScan
    from nav_msgs.msg import Odometry
    from rclpy.qos import qos_profile_sensor_data
    from time import sleep
    rclpy.init()
    node=rclpy.create_node('onboard_web_driver')
    pub=node.create_publisher(Twist,'/cmd_vel',1)
    node.create_subscription(Image,'/image',video,qos_profile_sensor_data)
    node.create_subscription(Odometry,'/odom',odom,qos_profile_sensor_data)
    node.create_subscription(LaserScan,'/scan',lambda msg: scans.scan(msg,monotonic()),qos_profile_sensor_data)
    def tick():
        # In direct Twist mode the base subscribes to /none for its unused
        # Ackermann input. Reject a second command source or the old converter.
        good=(node.count_publishers('/cmd_vel')==1 and pub.get_subscription_count()>0
              and node.count_publishers('/ackermann_cmd')==0
              and node.count_subscribers('/ackermann_cmd')==0
              and node.count_subscribers('/none')==1 and node.count_publishers('/none')==0)
        with lock:
            g.graph=good
            v,w=g.output(monotonic())
            msg=Twist()
            msg.linear.x=float(v)
            msg.angular.z=float(w)
            pub.publish(msg)
    node.create_timer(.04,tick)
    server=Server()
    threading.Thread(target=server.serve_forever,daemon=True).start()
    def shutdown(*args): raise KeyboardInterrupt
    signal.signal(signal.SIGINT,shutdown)
    signal.signal(signal.SIGTERM,shutdown)
    try: rclpy.spin(node)
    except KeyboardInterrupt: pass
    finally:
        with lock:
            g.stop()
            g.graph=False
        for _ in range(5):
            pub.publish(Twist())
            sleep(.04)
        server.shutdown()
        node.destroy_node()
        rclpy.shutdown()

if __name__=='__main__':
    with low_latency():
        main()
