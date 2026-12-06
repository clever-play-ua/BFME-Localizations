"""Build the release EasyCSFEditor_<version>.exe of the Rust version.
  1. cargo build --release (GNU toolchain; the self-contained mingw tools must be on PATH, done here)
  2. copy target/release/easy_csf_editor.exe -> RUST/EasyCSFEditor_<version>.exe
  3. put the icon (ASSETS/icon.ico, every size) and the version info (name, version, author) into the .exe with the
     Windows UpdateResource API (no rc.exe / windres needed), so Explorer shows the yellow .CSF icon and the details.
usage: python make_exe.py"""
import ctypes, os, re, shutil, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ICO = os.path.join(HERE, '..', 'ASSETS', 'icon.ico')
VERSION = re.search(r'^version = "([\d.]+)"', open(os.path.join(HERE, 'Cargo.toml'), encoding='utf-8').read(), re.M).group(1)
SHORT = '.'.join(VERSION.split('.')[:2])  # 0.5.0 -> 0.5
OUT = os.path.join(HERE, f'EasyCSFEditor_{SHORT.replace(".", "_")}.exe')


def build():
    env = dict(os.environ)
    tools = os.path.expanduser(r'~\.rustup\toolchains\stable-x86_64-pc-windows-gnu\lib\rustlib\x86_64-pc-windows-gnu\bin\self-contained')
    env['PATH'] = tools + os.pathsep + env['PATH']
    subprocess.run(['cargo', 'build', '--release'], cwd=HERE, env=env, check=True)
    shutil.copy(os.path.join(HERE, 'target', 'release', 'easy_csf_editor.exe'), OUT)


def icon_resources():
    """RT_ICON pictures + the RT_GROUP_ICON directory that points at them"""
    b = open(ICO, 'rb').read()
    count = struct.unpack('<H', b[4:6])[0]
    group = struct.pack('<HHH', 0, 1, count)
    icons = []
    for i in range(count):
        w, h, colors, res, planes, bpp, size, off = struct.unpack('<BBBBHHII', b[6 + 16 * i:22 + 16 * i])
        icons.append((i + 1, b[off:off + size]))
        group += struct.pack('<BBBBHHIH', w, h, colors, res, planes, bpp, size, i + 1)
    return icons, group


def version_resource():
    def pad(b):
        return b + b'\0' * ((4 - len(b) % 4) % 4)

    def block(key, value=b'', wtype=1, children=b''):
        """one VS_VERSIONINFO node: wLength, wValueLength, wType, key, padding, value, padding, children"""
        data = pad(struct.pack('<HHH', 0, 0, 0) + (key + '\0').encode('utf-16-le')) + value
        if children:
            data = pad(data) + children
        value_len = len(value) // 2 if wtype == 1 else len(value)  # text: in characters, binary: in bytes
        return struct.pack('<HHH', len(data), value_len, wtype) + data[6:]

    def string(key, value):
        return pad(block(key, (value + '\0').encode('utf-16-le')))

    parts = [int(x) for x in (VERSION + '.0.0.0').split('.')[:4]]
    ms, ls = parts[0] << 16 | parts[1], parts[2] << 16 | parts[3]
    fixed = struct.pack('<13I', 0xFEEF04BD, 0x00010000, ms, ls, ms, ls, 0x3F, 0, 0x40004, 1, 0, 0, 0)
    strings = b''.join(string(k, v) for k, v in [
        ('CompanyName', 'Clever Play UA'),
        ('FileDescription', 'Easy CSF Editor'),
        ('FileVersion', VERSION),
        ('InternalName', 'EasyCSFEditor'),
        ('LegalCopyright', 'Clever Play UA'),
        ('OriginalFilename', os.path.basename(OUT)),
        ('ProductName', 'Easy CSF Editor'),
        ('ProductVersion', VERSION),
        ('Comments', 'Edit EA .csf string tables (BFME, C&C Generals...). https://t.me/clever_play_chat'),
    ])
    table = block('040904B0', children=strings)
    sfi = block('StringFileInfo', children=pad(table))
    var = block('Translation', struct.pack('<HH', 0x0409, 1200), wtype=0)
    vfi = block('VarFileInfo', children=pad(var))
    return block('VS_VERSION_INFO', fixed, wtype=0, children=pad(sfi) + vfi)


def add_resources(exe):
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.BeginUpdateResourceW.restype = ctypes.c_void_p
    k.BeginUpdateResourceW.argtypes = [ctypes.c_wchar_p, ctypes.c_int]
    k.UpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ushort, ctypes.c_char_p, ctypes.c_uint]
    k.EndUpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    h = k.BeginUpdateResourceW(exe, False)
    if not h:
        raise OSError(ctypes.get_last_error(), 'BeginUpdateResource')
    lang = 0x0409
    icons, group = icon_resources()
    for n, data in icons:
        assert k.UpdateResourceW(h, 3, n, lang, data, len(data)), 'RT_ICON'  # RT_ICON
    assert k.UpdateResourceW(h, 14, 1, lang, group, len(group)), 'RT_GROUP_ICON'  # id 1 = the icon Explorer shows
    ver = version_resource()
    assert k.UpdateResourceW(h, 16, 1, lang, ver, len(ver)), 'RT_VERSION'
    if not k.EndUpdateResourceW(h, False):
        raise OSError(ctypes.get_last_error(), 'EndUpdateResource')


if __name__ == '__main__':
    if '--no-build' not in sys.argv:
        build()
    add_resources(OUT)
    print(f'{OUT}  ({os.path.getsize(OUT) // 1024} KB)')
