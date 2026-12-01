"""Small static preview, not a general-purpose PNG decoder.

8-bit non-interlaced grayscale, gray+alpha, RGB and RGBA only. Verify the
container and inflated scanline budget; re-encode ONLY sampled pixels.
PNG reference: https://www.w3.org/TR/png-3/#9Filters
"""
import base64
import struct
import zlib

SIG = b"\x89PNG\r\n\x1a\n"
MAX_INPUT = 6 * 1024 * 1024
MAX_PIXELS = 1024 * 1024
MAX_EDGE = 320


def _chunk(t, data):
    return struct.pack(">I",len(data))+t+data+struct.pack(">I",zlib.crc32(t+data))


def _portable_scanlines(data):
    """Emit RFC 1950/1951 stored blocks; thumbnail bytes do not depend on zlib-ng.

    Input and output dimensions are already bounded. Use explicit block boundaries
    rather than a machine-dependent compressor heuristic for the canonical report.
    """
    body=bytearray(b"\x78\x01")
    for i in range(0,len(data),65535):
        block=data[i:i+65535]
        body.append(int(i+len(block)==len(data)))
        body.extend(struct.pack("<HH",len(block),len(block)^0xffff))
        body.extend(block)
    body.extend(struct.pack(">I",zlib.adler32(data)&0xffffffff))
    return bytes(body)


def _paeth(a,b,c):
    p = a+b-c
    da,db,dc = abs(p-a),abs(p-b),abs(p-c)
    return a if da<=db and da<=dc else b if db<=dc else c


def safe_png(data: bytes) -> str | None:
    if len(data)>MAX_INPUT or not data.startswith(SIG):
        return None
    w=h=channels=None
    pos=8
    fragments=[]
    closed_idat=False
    ended=False
    chunks=0
    while pos+12<=len(data):
        n=struct.unpack_from(">I",data,pos)[0]
        t=data[pos+4:pos+8]
        if pos+12+n>len(data) or chunks>=4096:
            return None
        body=data[pos+8:pos+8+n]
        crc=struct.unpack_from(">I",data,pos+8+n)[0]
        if zlib.crc32(body,zlib.crc32(t))!=crc:
            return None
        pos+=n+12
        chunks+=1
        if t==b"IHDR":
            if chunks!=1 or n!=13: return None
            w,h,depth,ctype,cm,fm,inter=struct.unpack(">IIBBBBB",body)
            channels={0:1,2:3,4:2,6:4}.get(ctype)
            if not channels or depth!=8 or cm or fm or inter or not(0<w<=4096 and 0<h<=4096) or w*h>MAX_PIXELS:
                return None
        elif w is None:
            return None
        elif t==b"IDAT":
            if closed_idat: return None
            fragments.append(body)
        elif t==b"IEND":
            if n or pos!=len(data) or not fragments: return None
            ended=True
            break
        else:
            if fragments: closed_idat=True
            # Never parse animation or color-key transparency as opaque pixels.
            if t in {b"acTL",b"fcTL",b"fdAT",b"tRNS"} or not t.isalpha():
                return None
            if t[0]<97 and t!=b"PLTE": return None
    if not ended: return None
    stride=w*channels
    expect=(1+stride)*h
    try:
        stream=zlib.decompressobj()
        raw=stream.decompress(b"".join(fragments),expect+1)
    except zlib.error:
        return None
    if len(raw)!=expect or not stream.eof or stream.unused_data or stream.unconsumed_tail:
        return None
    scale=max(w,h,MAX_EDGE)
    ow=max(1,w*MAX_EDGE//scale)
    oh=max(1,h*MAX_EDGE//scale)
    xs=[x*w//ow for x in range(ow)]
    ys={y*h//oh for y in range(oh)}
    prev=bytearray(stride)
    out=bytearray()
    for y in range(h):
        start=y*(stride+1)
        f=raw[start]
        row=bytearray(raw[start+1:start+1+stride])
        if f>4: return None
        if f:
            for i,v in enumerate(row):
                a=row[i-channels] if i>=channels else 0
                b=prev[i]
                c=prev[i-channels] if i>=channels else 0
                p=a if f==1 else b if f==2 else (a+b)//2 if f==3 else _paeth(a,b,c)
                row[i]=(v+p)&255
        if y in ys:
            out.append(0)
            for x in xs:
                i=x*channels
                if channels<3:
                    out.extend([row[i]]*3)
                else:
                    out.extend(row[i:i+3])
                out.append(row[i+channels-1] if channels in {2,4} else 255)
        prev=row
    ihdr=struct.pack(">IIBBBBB",ow,oh,8,6,0,0,0)
    new=SIG+_chunk(b"IHDR",ihdr)+_chunk(b"IDAT",_portable_scanlines(out))+_chunk(b"IEND",b"")
    return base64.b64encode(new).decode("ascii")
