import ctypes, struct, sys, os
exe = sys.argv[1]
ICO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ASSETS', 'icon.ico')
MANIFEST = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
 <dependency><dependentAssembly><assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0" processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/></dependentAssembly></dependency>
 <application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings>
  <dpiAware xmlns="http://schemas.microsoft.com/SMI/2005/WindowsSettings">true/pm</dpiAware>
  <dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">PerMonitorV2</dpiAwareness>
 </windowsSettings></application>
 <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application></compatibility>
</assembly>'''
k = ctypes.WinDLL('kernel32', use_last_error=True)
k.BeginUpdateResourceW.restype = ctypes.c_void_p; k.BeginUpdateResourceW.argtypes = [ctypes.c_wchar_p, ctypes.c_int]
k.UpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ushort, ctypes.c_char_p, ctypes.c_uint]
k.EndUpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_int]
h = k.BeginUpdateResourceW(exe, False)
b = open(ICO, 'rb').read(); n = struct.unpack('<H', b[4:6])[0]; group = struct.pack('<HHH', 0, 1, n)
for i in range(n):
    e = struct.unpack('<BBBBHHII', b[6 + 16 * i:22 + 16 * i]); data = b[e[7]:e[7] + e[6]]
    assert k.UpdateResourceW(h, 3, i + 1, 0x409, data, len(data))
    group += struct.pack('<BBBBHHIH', *e[:7], i + 1)
assert k.UpdateResourceW(h, 14, 1, 0x409, group, len(group))
assert k.UpdateResourceW(h, 24, 1, 0x409, MANIFEST, len(MANIFEST))
assert k.EndUpdateResourceW(h, False)
print('resources ok', os.path.getsize(exe) // 1024, 'KB')
