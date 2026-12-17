import base64
import re

CHUNK = re.compile(rb"\x1b_G([^;\x1b]*)(?:;([^\x1b]*))?\x1b\\")


def images(raw):
    found, keys, payload = [], None, []
    for chunk in CHUNK.finditer(raw):
        chunk_keys = dict(pair.split("=", 1) for pair in chunk.group(1).decode().split(",") if pair)
        keys = chunk_keys if keys is None else keys
        payload.append(chunk.group(2) or b"")
        if chunk_keys.get("m") != "1":
            found.append((keys, base64.b64decode(b"".join(payload))))
            keys, payload = None, []
    return found
