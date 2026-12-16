import base64
import hashlib
import json
import socket
import struct
import threading
import unittest

from tests.vm import cdp

SMALL, MEDIUM, LARGE = 5, 300, 70000


def server_frame(opcode, payload, final=True):
    length = len(payload)
    head = bytes([(0x80 if final else 0) | opcode])
    if length < 126:
        return head + bytes([length]) + payload
    if length < 1 << 16:
        return head + bytes([126]) + struct.pack(">H", length) + payload
    return head + bytes([127]) + struct.pack(">Q", length) + payload


def text_frames(message, parts=1):
    body = json.dumps(message).encode()
    size = -(-len(body) // parts)
    chunks = [body[index:index + size] for index in range(0, len(body), size)]
    return [server_frame(cdp.TEXT if index == 0 else cdp.CONTINUATION, chunk, index == len(chunks) - 1)
            for index, chunk in enumerate(chunks)]


class FakeDevTools:
    def __init__(self, targets, respond):
        self.targets, self.respond = targets, respond
        self.upgrades, self.requests, self.masked, self.pongs = [], [], [], []
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen()
        self.port = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def close(self):
        self.listener.close()

    def serve(self):
        while True:
            try:
                connection, _ = self.listener.accept()
            except OSError:
                return
            threading.Thread(target=self.handle, args=(connection,), daemon=True).start()

    def handle(self, connection):
        with connection:
            request = b""
            while b"\r\n\r\n" not in request:
                chunk = connection.recv(4096)
                if not chunk:
                    return
                request += chunk
            head, _, rest = request.partition(b"\r\n\r\n")
            lines = head.decode().split("\r\n")
            headers = {name.lower(): value.strip() for name, _, value in (line.partition(":") for line in lines[1:])}
            if lines[0].split()[1] == "/json/list":
                listing = json.dumps([{**target, "webSocketDebuggerUrl": f"ws://127.0.0.1:{self.port}/devtools/page/{target['id']}"}
                                      for target in self.targets]).encode()
                connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                                   + str(len(listing)).encode() + b"\r\n\r\n" + listing)
                return
            self.upgrades.append((lines[0].split()[1], headers))
            accept = base64.b64encode(hashlib.sha1((headers["sec-websocket-key"] + cdp.GUID).encode()).digest()).decode()
            connection.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                                f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())
            self.converse(connection, rest)

    def converse(self, connection, buffered):
        def read(count):
            nonlocal buffered
            while len(buffered) < count:
                chunk = connection.recv(65536)
                if not chunk:
                    raise EOFError
                buffered += chunk
            data, buffered = buffered[:count], buffered[count:]
            return data

        try:
            while True:
                first, second = read(2)
                length = second & 0x7F
                if length == 126:
                    length = struct.unpack(">H", read(2))[0]
                elif length == 127:
                    length = struct.unpack(">Q", read(8))[0]
                self.masked.append(bool(second & 0x80))
                key = read(4)
                payload = bytes(byte ^ key[index % 4] for index, byte in enumerate(read(length)))
                if first & 0x0F == cdp.PONG:
                    self.pongs.append(payload)
                    continue
                message = json.loads(payload)
                self.requests.append(message)
                for frame in self.respond(message):
                    connection.sendall(frame)
        except (EOFError, OSError):
            return


def page(identifier, title, kind="page"):
    return {"id": identifier, "type": kind, "title": title}


def echo(message):
    return text_frames({"id": message["id"], "result": {"method": message["method"]}})


class Roundtrip(unittest.TestCase):
    def serve(self, respond, targets=None):
        server = FakeDevTools(targets or [page("one", "Spotify")], respond)
        self.addCleanup(server.close)
        return server

    def test_handshake_and_text_frames_roundtrip(self):
        server = self.serve(echo)
        session = cdp.connect(server.port)
        self.addCleanup(session.close)
        self.assertEqual(session.call("Browser.getVersion"), {"method": "Browser.getVersion"})
        self.assertEqual(session.call("DOM.enable", {"depth": 1}), {"method": "DOM.enable"})
        path, headers = server.upgrades[0]
        self.assertEqual(path, "/devtools/page/one")
        self.assertEqual(headers["upgrade"].lower(), "websocket")
        self.assertEqual(headers["sec-websocket-version"], "13")
        self.assertNotIn("origin", headers)
        self.assertEqual([request["id"] for request in server.requests], [1, 2])
        self.assertEqual(server.requests[1]["params"], {"depth": 1})
        self.assertTrue(server.masked and all(server.masked))

    def test_large_reply_with_extended_length_and_fragments(self):
        def respond(message):
            pad = {"small": SMALL, "medium": MEDIUM, "large": LARGE}[message["method"]]
            reply = {"id": message["id"], "result": {"pad": "x" * pad}}
            noise = [server_frame(cdp.TEXT, json.dumps({"method": "Page.frameNavigated", "params": {}}).encode()),
                     server_frame(cdp.PING, b"hello")]
            frames = text_frames(reply, parts=3 if pad == LARGE else 1)
            return noise + [frames[0], server_frame(cdp.PING, b"mid")] + frames[1:]

        server = self.serve(respond)
        session = cdp.connect(server.port)
        self.addCleanup(session.close)
        for name, size in (("small", SMALL), ("medium", MEDIUM), ("large", LARGE)):
            with self.subTest(size=name):
                self.assertEqual(session.call(name), {"pad": "x" * size})
        self.assertEqual(set(server.pongs), {b"hello", b"mid"})

    def test_a_close_frame_is_an_error(self):
        server = self.serve(lambda message: [server_frame(cdp.CLOSE, b"")])
        session = cdp.connect(server.port)
        self.addCleanup(session.close)
        with self.assertRaises(cdp.CdpError):
            session.call("Page.enable")

    def test_protocol_errors_raise(self):
        server = self.serve(lambda message: text_frames({"id": message["id"], "error": {"code": -32601, "message": "no such method"}}))
        session = cdp.connect(server.port)
        self.addCleanup(session.close)
        with self.assertRaisesRegex(cdp.CdpError, "no such method"):
            session.call("Nope.nope")

    def test_evaluate_returns_the_value_and_raises_on_exception_details(self):
        def respond(message):
            expression = message["params"]["expression"]
            if expression == "throw":
                result = {"result": {"type": "object"}, "exceptionDetails": {"text": "Uncaught",
                                                                                "exception": {"description": "Error: boom"}}}
            else:
                result = {"result": {"type": "object", "value": {"answer": [42, "x"]}}}
            return text_frames({"id": message["id"], "result": result})

        server = self.serve(respond)
        session = cdp.connect(server.port)
        self.addCleanup(session.close)
        self.assertEqual(session.evaluate("({answer: [42, 'x']})"), {"answer": [42, "x"]})
        self.assertTrue(server.requests[0]["params"]["returnByValue"])
        with self.assertRaisesRegex(cdp.CdpError, "Error: boom"):
            session.evaluate("throw")

    def test_target_is_picked_by_title(self):
        targets = [page("worker", "Spotify", kind="service_worker"), page("other", "DevTools"),
                   page("home", "Spotify - Home"), page("second", "Spotify Free")]
        server = self.serve(echo, targets)
        for wanted, expected in (("Home", "home"), ("Free", "second"), ("", "other")):
            with self.subTest(title=wanted):
                session = cdp.connect(server.port, wanted)
                session.close()
                self.assertEqual(server.upgrades[-1][0], f"/devtools/page/{expected}")
        with self.assertRaises(cdp.CdpError):
            cdp.connect(server.port, "Missing")


if __name__ == "__main__":
    unittest.main()
