import struct,sys,pathlib
p=pathlib.Path(sys.argv[1]); b=bytearray(p.read_bytes()); pe=struct.unpack_from('<I',b,0x3c)[0]; n=struct.unpack_from('<H',b,pe+6)[0]; opt=struct.unpack_from('<H',b,pe+20)[0]; start=pe+24+opt
for i in range(n):
 h=start+40*i
 if b[h:h+8].rstrip(b'\0')==b'.rsrc':
  va,raw=struct.unpack_from('<I',b,h+12)[0],struct.unpack_from('<I',b,h+20)[0];break
else:raise RuntimeError('missing resources')
# resource data entries are contiguous; data blobs 4-byte aligned after directory tables
ptr=0x1c0
for i in range(8):
 off=raw+0x140+i*16; sz=struct.unpack_from('<I',b,off+4)[0]; struct.pack_into('<I',b,off,va+ptr); signature=bytes(b[raw+ptr:raw+ptr+8]); assert signature.startswith(b'\x89PNG') if i<7 else signature.startswith(b'\x00\x00\x01\x00');ptr=(ptr+sz+3)&~3
p.write_bytes(b)
