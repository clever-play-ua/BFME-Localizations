import struct
def read(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[8:12])[0]; i=24; out={}
    for _ in range(n):
        assert b[i:i+4]==b' LBL', b[i:i+4]; cnt,ln=struct.unpack('<II',b[i+4:i+12]); name=b[i+12:i+12+ln].decode('latin1'); i+=12+ln
        val=''
        for _ in range(cnt):
            tag=b[i:i+4]; l=struct.unpack('<I',b[i+4:i+8])[0]; raw=b[i+8:i+8+l*2]; i+=8+l*2
            val=bytes(~c&0xff for c in raw).decode('utf-16-le')
            if tag==b'WRTS': l2=struct.unpack('<I',b[i:i+4])[0]; i+=4+l2
        out[name]=val
    return out
