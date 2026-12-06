"""tests: build a small .big archive and read one back (BIG4, as EA's tools write it)"""
import struct


def build(path, entries, gaps=(), trailer=b'L253\0'):
    """entries = [(name, bytes)]; gaps = indexes of files followed by 3 bytes of padding (EA's archives have such gaps)"""
    table = sum(8 + len(n.encode('latin-1')) + 1 for n, _ in entries)
    first = 16 + table + len(trailer)
    pos, out = first, []
    for k, (n, data) in enumerate(entries):
        out.append(pos)
        pos += len(data) + (3 if k in gaps else 0)
    b = bytearray(b'BIG4' + struct.pack('<I', pos) + struct.pack('>II', len(entries), first))
    for (n, data), p in zip(entries, out):
        b += struct.pack('>II', p, len(data)) + n.encode('latin-1') + b'\0'
    b += trailer
    for k, (n, data) in enumerate(entries):
        b += data + (b'\0\0\0' if k in gaps else b'')
    open(path, 'wb').write(bytes(b))


def read(path):
    """(header ok, [(name, bytes)] in table order)"""
    b = open(path, 'rb').read()
    n = struct.unpack('>I', b[8:12])[0]
    o, out = 16, []
    for _ in range(n):
        p, s = struct.unpack('>II', b[o:o + 8]); o += 8
        e = b.index(b'\0', o); name = b[o:e].decode('latin-1'); o = e + 1
        out.append((name, b[p:p + s]))
    ok = b[:3] == b'BIG' and struct.unpack('<I', b[4:8])[0] == len(b)
    return ok, out
