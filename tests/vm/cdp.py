import base64
import hashlib
import http.client
import json
import os
import socket
import struct
from urllib.parse import urlsplit

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
TEXT, BINARY, CLOSE, PING, PONG, CONTINUATION = 0x1, 0x2, 0x8, 0x9, 0xA, 0x0
TIMEOUT_SECONDS = 30


class CdpError(RuntimeError):
    pass


def pick_target(targets, title_contains=""):
    for target in targets:
        if target.get("type") == "page" and title_contains in target.get("title", "") and target.get("webSocketDebuggerUrl"):
            return target
    raise CdpError(f"no page with {title_contains!r} in its title among {[t.get('title') for t in targets]}")


def encode_frame(opcode, payload, mask=True):
    length = len(payload)
    head = bytes([0x80 | opcode])
    flag = 0x80 if mask else 0
    if length < 126:
        head += bytes([flag | length])
    elif length < 1 << 16:
        head += bytes([flag | 126]) + struct.pack(">H", length)
    else:
        head += bytes([flag | 127]) + struct.pack(">Q", length)
    if not mask:
        return head + payload
    key = os.urandom(4)
    return head + key + bytes(byte ^ key[index % 4] for index, byte in enumerate(payload))


class Session:
    def __init__(self, sock, buffered=b""):
        self.sock = sock
        self.buffered = buffered
        self.last_id = 0

    def _read(self, count):
        while len(self.buffered) < count:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise CdpError("the DevTools socket closed")
            self.buffered += chunk
        data, self.buffered = self.buffered[:count], self.buffered[count:]
        return data

    def _frame(self):
        first, second = self._read(2)
        length = second & 0x7F
        if length == 126:
            length = struct.unpack(">H", self._read(2))[0]
        elif length == 127:
            length = struct.unpack(">Q", self._read(8))[0]
        key = self._read(4) if second & 0x80 else None
        payload = self._read(length)
        if key:
            payload = bytes(byte ^ key[index % 4] for index, byte in enumerate(payload))
        return first & 0x80 != 0, first & 0x0F, payload

    def _message(self):
        parts = []
        while True:
            final, opcode, payload = self._frame()
            if opcode == PING:
                self.sock.sendall(encode_frame(PONG, payload))
            elif opcode == CLOSE:
                raise CdpError("the DevTools socket was closed by the browser")
            elif opcode in (TEXT, BINARY, CONTINUATION):
                parts.append(payload)
                if final:
                    return json.loads(b"".join(parts))

    def call(self, method, params=None):
        self.last_id += 1
        wanted = self.last_id
        self.sock.sendall(encode_frame(TEXT, json.dumps({"id": wanted, "method": method, "params": params or {}}).encode()))
        while True:
            message = self._message()
            if message.get("id") != wanted:
                continue
            if "error" in message:
                raise CdpError(f"{method}: {message['error']}")
            return message.get("result", {})

    def evaluate(self, expression):
        result = self.call("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in result:
            details = result["exceptionDetails"]
            raise CdpError(details.get("exception", {}).get("description") or details.get("text", "evaluation failed"))
        return result["result"].get("value")

    def close(self):
        self.sock.close()


def handshake(host, port, path):
    sock = socket.create_connection((host, port), timeout=TIMEOUT_SECONDS)
    key = base64.b64encode(os.urandom(16)).decode()
    sock.sendall((f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    received = b""
    while b"\r\n\r\n" not in received:
        chunk = sock.recv(4096)
        if not chunk:
            raise CdpError("the DevTools endpoint closed during the handshake")
        received += chunk
    head, _, rest = received.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    headers = {name.strip().lower(): value.strip() for name, _, value in (line.partition(":") for line in lines[1:])}
    accepted = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
    if " 101 " not in lines[0] or headers.get("sec-websocket-accept") != accepted:
        sock.close()
        raise CdpError(f"WebSocket upgrade refused: {lines[0]}")
    return Session(sock, rest)


def connect(port, target_title_contains="", host="127.0.0.1"):
    listing = http.client.HTTPConnection(host, port, timeout=TIMEOUT_SECONDS)
    try:
        listing.request("GET", "/json/list")
        targets = json.loads(listing.getresponse().read())
    finally:
        listing.close()
    address = urlsplit(pick_target(targets, target_title_contains)["webSocketDebuggerUrl"])
    return handshake(host, address.port or port, address.path)
