import atexit
import itertools
import os
import signal
import socket
import struct
import sys
from pathlib import Path

SERVICE = "org.kde.ichor.fixture"
PATH = "/runner"
INTERFACE = "org.kde.krunner1"
QUERY = "ichorfix"
DESKTOP = f"""[Desktop Entry]
Name=Ichor fixture
Type=Service
X-KDE-ServiceTypes=Plasma/Runner
X-KDE-PluginInfo-Name=ichorfixture
X-KDE-PluginInfo-Version=1.0
X-KDE-PluginInfo-EnabledByDefault=true
X-Plasma-API=DBus
X-Plasma-DBusRunner-Service={SERVICE}
X-Plasma-DBusRunner-Path={PATH}
X-Plasma-Runner-Unique-Results=true
"""
HOME = Path(os.environ.get("HOME", "/"))
DESKTOP_FILE = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / "krunner/dbusplugins/ichor-fixture.desktop"

METHOD_CALL, METHOD_RETURN, ERROR = 1, 2, 3
NO_REPLY_EXPECTED = 1
PATH_FIELD, INTERFACE_FIELD, MEMBER_FIELD, REPLY_SERIAL, DESTINATION, SENDER, SIGNATURE = 1, 2, 3, 5, 6, 7, 8

# id, text, icon, category, category relevance, subtext. Baloo's own categories straddle Settings in stock order.
MATCHES = [
    ("exec://firefox", "Firefox", "firefox", "Applications", 100, "Web browser"),
    ("exec://firefox --private-window", "Firefox — New private window", "firefox", "Applications", 100, ""),
    ("file:///home/fedora/notes/firewall-rules.md", "firewall-rules.md", "text-markdown", "Dokumente", 70, "~/notes"),
    ("krunner_systemsettings_kcm_firewall", "Firewall", "security-high", "System Settings", 50, ""),
    ("file:///home/fedora/.mozilla/firefox-profile", "firefox-profile", "inode-directory", "Folders", 30, "~/.mozilla"),
]


class Writer:
    def __init__(self):
        self.data = bytearray()

    def align(self, size):
        self.data += b"\0" * (-len(self.data) % size)

    def byte(self, value):
        self.data.append(value)

    def u32(self, value):
        self.align(4)
        self.data += struct.pack("<I", value)

    def i32(self, value):
        self.align(4)
        self.data += struct.pack("<i", value)

    def double(self, value):
        self.align(8)
        self.data += struct.pack("<d", value)

    def string(self, text):
        raw = text.encode()
        self.u32(len(raw))
        self.data += raw + b"\0"

    def signature(self, text):
        self.byte(len(text))
        self.data += text.encode() + b"\0"

    def array(self, element_alignment, items):
        self.u32(0)
        start = len(self.data) - 4
        self.align(element_alignment)
        begin = len(self.data)
        for item in items:
            item(self)
        self.data[start:start + 4] = struct.pack("<I", len(self.data) - begin)


def string_entry(key, value):
    def write(out):
        out.align(8)
        out.string(key)
        out.signature("s")
        out.string(value)
    return write


def match_struct(match, rank):
    identifier, text, icon, category, category_relevance, subtext = match

    def write(out):
        out.align(8)
        out.string(identifier)
        out.string(text)
        out.string(icon)
        out.i32(category_relevance)
        out.double(1.0 - rank / 100)
        properties = [string_entry("category", category)] + ([string_entry("subtext", subtext)] if subtext else [])
        out.array(8, properties)
    return write


def matches_body(query):
    body = Writer()
    body.array(8, [match_struct(match, rank) for rank, match in enumerate(MATCHES)] if query == QUERY else [])
    return body.data, "a(sssida{sv})"


def empty_array_body(element_alignment, signature):
    body = Writer()
    body.array(element_alignment, [])
    return body.data, signature


def message(kind, serial, fields, body=b"", signature=""):
    out = Writer()
    for byte in (ord("l"), kind, 0, 1):
        out.byte(byte)
    out.u32(len(body))
    out.u32(serial)
    codes = list(fields)
    if signature:
        codes.append((SIGNATURE, "g", signature))

    def field(code, kind_signature, value):
        def write(target):
            target.align(8)
            target.byte(code)
            target.signature(kind_signature)
            {"s": target.string, "o": target.string, "u": target.u32, "g": target.signature}[kind_signature](value)
        return write
    out.array(8, [field(*entry) for entry in codes])
    out.align(8)
    return bytes(out.data) + bytes(body)


def read_exactly(connection, size):
    data = b""
    while len(data) < size:
        chunk = connection.recv(size - len(data))
        if not chunk:
            raise ConnectionError("the bus closed the connection")
        data += chunk
    return data


def read_message(connection):
    head = read_exactly(connection, 16)
    kind, flags, _, length, serial, fields_length = struct.unpack("<xBBBIII", head)
    rest = read_exactly(connection, fields_length + (-fields_length % 8) + length)
    fields, offset, text = {}, 0, rest[:fields_length]
    while offset < fields_length:
        offset += -offset % 8
        code, size = text[offset], text[offset + 1]
        kind_signature = text[offset + 2:offset + 2 + size].decode()
        offset += 3 + size
        if kind_signature in "so":
            offset += -offset % 4
            (count,) = struct.unpack_from("<I", text, offset)
            fields[code] = text[offset + 4:offset + 4 + count].decode()
            offset += 5 + count
        elif kind_signature == "u":
            offset += -offset % 4
            (fields[code],) = struct.unpack_from("<I", text, offset)
            offset += 4
        else:
            offset += 1 + text[offset] + 1
    return kind, flags, serial, fields, rest[fields_length + (-fields_length % 8):]


def first_string(body):
    (count,) = struct.unpack_from("<I", body, 0)
    return body[4:4 + count].decode()


def connect():
    address = os.environ["DBUS_SESSION_BUS_ADDRESS"]
    path = next(part.partition("=")[2] for part in address.removeprefix("unix:").split(",") if part.startswith("path="))
    connection = socket.socket(socket.AF_UNIX)
    connection.connect(path)
    connection.sendall(b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\n")
    if not read_line(connection).startswith(b"OK"):
        raise ConnectionError("the bus refused the EXTERNAL authentication")
    connection.sendall(b"BEGIN\r\n")
    return connection


def read_line(connection):
    line = b""
    while not line.endswith(b"\r\n"):
        line += read_exactly(connection, 1)
    return line


def call_bus(connection, serial, member, body=b"", signature=""):
    connection.sendall(message(METHOD_CALL, serial, [(PATH_FIELD, "o", "/org/freedesktop/DBus"), (DESTINATION, "s", "org.freedesktop.DBus"),
                                                      (INTERFACE_FIELD, "s", "org.freedesktop.DBus"), (MEMBER_FIELD, "s", member)],
                                body, signature))
    while True:
        kind, _, _, fields, reply = read_message(connection)
        if kind in (METHOD_RETURN, ERROR) and fields.get(REPLY_SERIAL) == serial:
            return kind, reply


def answer(connection, serials, serial, call, flags, body):
    member, sender = call.get(MEMBER_FIELD), call.get(SENDER)
    if call.get(INTERFACE_FIELD) == "org.freedesktop.DBus.Peer" and member == "Ping":
        reply, signature = b"", ""
    elif call.get(PATH_FIELD) != PATH or call.get(INTERFACE_FIELD) != INTERFACE:
        reply, signature = None, ""
    elif member == "Match":
        reply, signature = matches_body(first_string(body))
    elif member == "Actions":
        reply, signature = empty_array_body(8, "a(sss)")
    elif member == "Config":
        reply, signature = empty_array_body(8, "a{sv}")
    elif member in ("Run", "Teardown", "SetActivationToken"):
        reply, signature = b"", ""
    else:
        reply, signature = None, ""
    if flags & NO_REPLY_EXPECTED or sender is None:
        return
    fields = [(DESTINATION, "s", sender), (REPLY_SERIAL, "u", serial)]
    if reply is None:
        text = Writer()
        text.string("no such method")
        connection.sendall(message(ERROR, next(serials), [*fields, (4, "s", "org.freedesktop.DBus.Error.UnknownMethod")], text.data, "s"))
    else:
        connection.sendall(message(METHOD_RETURN, next(serials), fields, reply, signature))


def serve():
    DESKTOP_FILE.parent.mkdir(parents=True, exist_ok=True)
    DESKTOP_FILE.write_text(DESKTOP)
    atexit.register(DESKTOP_FILE.unlink, missing_ok=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    connection = connect()
    call_bus(connection, 1, "Hello")
    name = Writer()
    name.string(SERVICE)
    name.u32(0)
    call_bus(connection, 2, "RequestName", name.data, "su")
    serials = itertools.count(3)
    while True:
        kind, flags, serial, fields, body = read_message(connection)
        if kind == METHOD_CALL:
            answer(connection, serials, serial, fields, flags, body)


if __name__ == "__main__":
    serve()
