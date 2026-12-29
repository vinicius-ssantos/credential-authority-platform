import os
import signal
import subprocess
import sys
import unittest
from pathlib import Path

# A request is running when SIGTERM arrives: it must be answered, and the server must then exit by itself.
SERVER = """
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from cap.common import serve_until_stopped
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        print("started", flush=True)
        time.sleep(1)
        self.send_response(204)
        self.end_headers()
    def log_message(self, *args):
        pass
server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
print(server.server_address[1], flush=True)
serve_until_stopped(server)
"""
CLIENT = "import sys,urllib.request as u;print(u.build_opener(u.ProxyHandler({})).open(sys.argv[1],timeout=20).status)"


@unittest.skipUnless(os.name == "posix", "signals")
class Shutdown(unittest.TestCase):
    def test_request_in_flight_is_answered_then_the_server_exits(self):
        lab = Path(__file__).resolve().parents[1] / "lab"
        server = subprocess.Popen([sys.executable, "-B", "-c", SERVER], cwd=lab, stdout=subprocess.PIPE, text=True)
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.kill)
        port = server.stdout.readline().strip()
        client = subprocess.Popen([sys.executable, "-c", CLIENT, f"http://127.0.0.1:{port}/"],
                                  stdout=subprocess.PIPE, text=True)
        self.assertEqual(server.stdout.readline().strip(), "started")
        server.send_signal(signal.SIGTERM)
        self.assertEqual(client.communicate(timeout=20)[0].strip(), "204")
        self.assertEqual(server.wait(timeout=10), 0)


if __name__ == "__main__":
    unittest.main()
