import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
RGBA = 6
DEPTH = 8


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def encode(width, height, rgba):
    stride = 4 * width
    rows = b"".join(b"\x00" + rgba[y * stride:(y + 1) * stride] for y in range(height))
    header = struct.pack(">IIBBBBB", width, height, DEPTH, RGBA, 0, 0, 0)
    return SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def decode(data):
    if not data.startswith(SIGNATURE):
        raise ValueError("not a PNG")
    position, chunks = len(SIGNATURE), {}
    while position < len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        chunks.setdefault(kind, []).append(data[position + 8:position + 8 + length])
        position += 12 + length
    width, height, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", chunks[b"IHDR"][0])
    if (depth, colour, interlace) != (DEPTH, RGBA, 0):
        raise ValueError("only 8-bit RGBA without interlacing is supported")
    rows = zlib.decompress(b"".join(chunks[b"IDAT"]))
    stride = 4 * width
    if any(rows[y * (stride + 1)] for y in range(height)):
        raise ValueError("only filter 0 is supported")
    return width, height, b"".join(rows[y * (stride + 1) + 1:(y + 1) * (stride + 1)] for y in range(height))
