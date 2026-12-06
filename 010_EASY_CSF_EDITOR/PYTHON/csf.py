"""Read / write EA .csf string tables (C&C Generals, Zero Hour, BFME 1/2, RotWK, Age of the Ring, Red Alert 2...).

Layout (little-endian):
  header   ' FSC'  version u32  label_count u32  string_count u32  unknown u32  language u32
  label    ' LBL'  string_count u32  name_len u32  name (ASCII, name_len bytes)
  string   ' RTS'  char_count u32  text (UTF-16LE, every byte inverted with ~, char_count * 2 bytes)
        or 'WRTS'  same, followed by  extra_len u32  extra (ASCII, e.g. a sound file name)
Text is real UTF-16, so any language (Cyrillic, Arabic, Chinese...) is stored as is; tools that show it as
«@8=F…» read the bytes in a one-byte code page instead.
Everything is kept: label order, labels with 0 or several strings, WRTS extras, header fields -> an unchanged file
is written back byte for byte."""
import os, struct

_INV = bytes(range(255, -1, -1))  # byte -> ~byte, used with bytes.translate (fast on big files)


class CsfError(Exception):
    pass


class Label:
    __slots__ = ('name', 'strings')

    def __init__(self, name, strings=None):
        self.name = name
        self.strings = strings if strings is not None else [['', None]]  # [text, wrts_extra or None]

    @property
    def text(self):
        return self.strings[0][0] if self.strings else ''

    @text.setter
    def text(self, value):
        if self.strings:
            self.strings[0][0] = value
        else:
            self.strings = [[value, None]]


class CsfFile:
    def __init__(self):
        self.version, self.unknown, self.language = 3, 0, 0
        self.labels = []

    @classmethod
    def load(cls, path):
        b = open(path, 'rb').read()
        if b[:4] != b' FSC':
            raise CsfError('not a CSF file (no " FSC" header)')
        f = cls()
        f.version, n_labels, _n_strings, f.unknown, f.language = struct.unpack('<5I', b[4:24])
        pos = 24
        try:
            for _ in range(n_labels):
                tag = b[pos:pos + 4]
                if tag != b' LBL':
                    raise CsfError(f'expected " LBL" at byte {pos}, found {tag!r}')
                count, ln = struct.unpack('<II', b[pos + 4:pos + 12]); pos += 12
                name = b[pos:pos + ln].decode('latin-1'); pos += ln
                strings = []
                for _ in range(count):
                    tag = b[pos:pos + 4]
                    if tag not in (b' RTS', b'WRTS'):
                        raise CsfError(f'expected " RTS"/"WRTS" at byte {pos} (label {name}), found {tag!r}')
                    n = struct.unpack('<I', b[pos + 4:pos + 8])[0]; pos += 8
                    text = b[pos:pos + n * 2].translate(_INV).decode('utf-16-le', 'surrogatepass'); pos += n * 2
                    extra = None
                    if tag == b'WRTS':
                        en = struct.unpack('<I', b[pos:pos + 4])[0]; pos += 4
                        extra = b[pos:pos + en].decode('latin-1'); pos += en
                    strings.append([text, extra])
                f.labels.append(Label(name, strings))
        except struct.error:
            raise CsfError(f'file is cut short near byte {pos}')
        return f

    def to_bytes(self):
        out = bytearray()
        n_strings = sum(len(l.strings) for l in self.labels)
        out += b' FSC' + struct.pack('<5I', self.version, len(self.labels), n_strings, self.unknown, self.language)
        for l in self.labels:
            name = l.name.encode('latin-1')
            out += b' LBL' + struct.pack('<II', len(l.strings), len(name)) + name
            for text, extra in l.strings:
                raw = text.encode('utf-16-le', 'surrogatepass')
                out += (b'WRTS' if extra is not None else b' RTS') + struct.pack('<I', len(raw) // 2)
                out += raw.translate(_INV)
                if extra is not None:
                    e = extra.encode('latin-1')
                    out += struct.pack('<I', len(e)) + e
        return bytes(out)

    def save(self, path, sync=False):
        data = self.to_bytes()
        tmp = path + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(data)
            if sync:  # force it onto the disk now (survives a power cut)
                f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)  # never leaves a half-written file behind


LANGUAGES = {0: 'English (US)', 1: 'English (UK)', 2: 'German', 3: 'French', 4: 'Spanish', 5: 'Italian', 6: 'Japanese',
             7: 'Jabber', 8: 'Korean', 9: 'Chinese', 10: 'unused', 11: 'Brazilian', 12: 'Polish', 13: 'unknown',
             14: 'Russian', 15: 'Arabic'}
