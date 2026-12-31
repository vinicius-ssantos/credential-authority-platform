"""Carry TCP bytes from the published private address to the broker. It holds no key and reads nothing.

TLS runs end to end between the remote client and the broker, so this process sees ciphertext only. It exists so
that the broker stays on internal networks, without a way out.
"""
import socket
import socketserver
import threading

from .common import serve_until_stopped

TARGET = ("broker", 8080)
MAX_CONNECTIONS = 32
IDLE_SECONDS = 30
MAX_SECONDS = 120  # In total: a peer that trickles bytes cannot keep a slot.
_slots = threading.BoundedSemaphore(MAX_CONNECTIONS)


def pump(source, sink):
    try:
        while data := source.recv(16384):
            sink.sendall(data)
    except OSError:
        pass
    finally:
        for side, how in ((sink, socket.SHUT_WR), (source, socket.SHUT_RD)):
            try:
                side.shutdown(how)
            except OSError:
                pass


def cut(*sockets):
    for side in sockets:
        try:
            side.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        if not _slots.acquire(blocking=False):
            return
        try:
            with socket.create_connection(TARGET, timeout=10) as upstream:
                self.request.settimeout(IDLE_SECONDS)
                upstream.settimeout(IDLE_SECONDS)
                deadline = threading.Timer(MAX_SECONDS, cut, (self.request, upstream))
                deadline.daemon = True
                deadline.start()
                try:
                    back = threading.Thread(target=pump, args=(upstream, self.request))
                    back.start()
                    pump(self.request, upstream)
                    back.join()
                finally:
                    deadline.cancel()
        except OSError:
            pass
        finally:
            _slots.release()


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    serve_until_stopped(Server(("0.0.0.0", 8080), Relay))
