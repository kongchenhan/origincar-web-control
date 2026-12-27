"""HTTPS on the current wlan0 IPv4 address only."""
import fcntl
import ipaddress
import socket
import ssl
import struct
import subprocess
import threading
from http.server import ThreadingHTTPServer

LOCAL_NAME = 'ubuntu.local'


def address():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            data = fcntl.ioctl(sock, 0x8915, struct.pack('256s', b'wlan0'))  # SIOCGIFADDR
            return socket.inet_ntoa(data[20:24])
    except OSError:
        return None


def valid_host(headers, ip, port):
    return headers.get_all('Host') in ([f'{ip}:{port}'], [f'{LOCAL_NAME}:{port}'])


def valid_origin(headers):
    return headers.get_all('Origin') == ['https://' + headers['Host']]


def context(config, ip):
    # Preserve the original certificate and key. Cache one alternate IP certificate.
    ip = str(ipaddress.IPv4Address(ip))
    key = config / 'key.pem'
    cached = config / 'wifi-cert.pem'
    for cert in (config / 'cert.pem', cached):
        if not cert.exists():
            continue
        san = subprocess.check_output(['openssl','x509','-in',str(cert),'-noout',
                                       '-ext','subjectAltName'], text=True, timeout=4)
        names = san.splitlines()[-1].strip().split(', ')
        if 'IP Address:' + ip in names and 'DNS:' + LOCAL_NAME in names:
            break
    else:
        cert = cached
        tmp = config / 'wifi-cert.tmp'
        subprocess.run(['openssl','req','-new','-x509','-key',str(key),'-days','730',
                        '-subj','/CN=' + LOCAL_NAME,'-addext',
                        f'subjectAltName=DNS:{LOCAL_NAME},IP:{ip}','-out',str(tmp)],
                       check=True, timeout=8)
        tmp.replace(cert)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(cert, key)
    return tls


class Listener(ThreadingHTTPServer):
    active = True

    def get_request(self):
        sock, peer = super().get_request()
        return self.tls.wrap_socket(sock, server_side=True, do_handshake_on_connect=False), peer


class WifiServer:
    def __init__(self, config, port, handler, disconnect):
        self.config, self.port = config, port
        self.handler, self.disconnect = handler, disconnect
        self.closed = threading.Event()

    def serve_forever(self):
        while not self.closed.is_set():
            ip = address()
            if not ip:
                self.closed.wait(.5)
                continue
            try:
                tls = context(self.config, ip)
                with Listener((ip, self.port), self.handler) as listener:
                    listener.tls = tls
                    listener.timeout = .5
                    print(f'Wi-Fi HTTPS listening on {ip}:{self.port}', flush=True)
                    try:
                        while not self.closed.is_set() and address() == ip:
                            listener.handle_request()
                    finally:
                        self.disconnect(listener)
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                print('Wi-Fi HTTPS retry:', exc, flush=True)
                self.closed.wait(2)

    def shutdown(self):
        self.closed.set()
