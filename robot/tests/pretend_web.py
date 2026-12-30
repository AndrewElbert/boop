"""A little web server on this Mac that plays the internet, with all its good and bad manners: it hangs up, breaks off, is slow, sends us on. Not a test itself (test_places.py uses it)."""
import gzip, http.server, threading, time


class House(http.server.BaseHTTPRequestHandler):
    """/plain, /packed ... each path is one way to behave. seen: every question with the number of the line it came on."""
    protocol_version, seen, lines, slow, packs = "HTTP/1.1", [], 0, 0.3, False

    def setup(self):
        super().setup()
        House.lines += 1
        self.number, self.asked = House.lines, 0

    def log_message(self, *a):
        pass

    def say(self, body=b"hello", status=200, length=None, **heads):
        self.send_response(status)
        for k, v in heads.items():
            self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(body) if length is None else length))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        name = self.path.partition("?")[0][1:]
        self.asked += 1
        House.seen.append((name, self.number))
        packs = House.packs = "gzip" in self.headers.get("Accept-Encoding", "")
        if name == "packed":
            self.say(gzip.compress(b"x" * 5000) if packs else b"x" * 5000, **({"Content_Encoding": "gzip"} if packs else {}))
        elif name == "torn":                                        # the end of the packed answer is missing
            self.say(gzip.compress(bytes(range(256)) * 20)[:-40], Content_Encoding="gzip")
        elif name == "bomb":                                        # small on the way, huge at home
            self.say(gzip.compress(b"\0" * 30_000_000), Content_Encoding="gzip")
        elif name == "half":
            self.say(b"only this", length=100)
            self.close_connection = True
        elif name == "bye":
            self.say(Connection="close")
        elif name == "hangup":                                      # hangs up after the answer and does not say so
            self.say()
            self.close_connection = True
        elif name == "rude":                                        # hangs up in the moment when the next question comes
            if self.asked > 1:
                self.close_connection = True
            else:
                self.say()
        elif name == "pieces":
            self.send_response(200)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"5\r\nhello\r\n6\r\n there\r\n0\r\n\r\n")
        elif name == "moved":
            self.say(b"", 302, Location="/plain?from=there")
        elif name == "circle":
            self.say(b"", 302, Location="/circle")
        elif name in ("404", "429", "503"):
            self.say(b"no", int(name))
        elif name == "slow":
            time.sleep(House.slow)
            self.say(b"late %d" % len(House.seen))
        else:
            self.say()

    def do_POST(self):
        House.seen.append(("post", self.number))
        self.say(self.headers["Content-Type"].encode() + b" " + self.rfile.read(int(self.headers["Content-Length"])))


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), House)
server.daemon_threads = True
threading.Thread(target=server.serve_forever, daemon=True).start()
HOME = "http://127.0.0.1:%d/" % server.server_port
SPOT = "http", "127.0.0.1", server.server_port                       # how web.py calls this house
