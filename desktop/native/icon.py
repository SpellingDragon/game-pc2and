from PIL import Image,ImageDraw
import struct,io
im=Image.new('RGBA',(256,256));d=ImageDraw.Draw(im);d.rounded_rectangle((8,8,248,248),radius=52,fill='#17241f');d.rounded_rectangle((21,21,235,235),radius=43,outline='#3c6550',width=3)
d.rounded_rectangle((40,62,143,139),radius=10,outline='#a0e8b9',width=10);d.line((91,140,91,156),fill='#a0e8b9',width=9);d.line((66,157,116,157),fill='#a0e8b9',width=9)
d.rounded_rectangle((151,108,213,203),radius=12,fill='#91e2b2');d.rounded_rectangle((159,118,205,184),radius=5,fill='#17241f');d.ellipse((178,190,186,198),fill='#17241f');d.line((114,89,181,89),fill='#91e2b2',width=9);d.line((166,73,184,89,166,105),fill='#91e2b2',width=9,joint='curve')
sizes=[16,24,32,48,64,128,256];frames=[]
for s in sizes:
 b=io.BytesIO();im.resize((s,s),Image.Resampling.LANCZOS).save(b,format='PNG');frames.append(b.getvalue())
head=struct.pack('<HHH',0,1,len(sizes));offset=6+16*len(sizes);grp=head;ico=head
for i,(s,b) in enumerate(zip(sizes,frames),1):
 common=struct.pack('<BBBBHHI',s%256,s%256,0,0,1,32,len(b));ico+=common+struct.pack('<I',offset);grp+=common+struct.pack('<H',i);offset+=len(b);open(f'icon{i}.png','wb').write(b)
open('Studio.ico','wb').write(ico+b''.join(frames));open('group.bin','wb').write(grp)
a=['.section .rsrc,"dr"','.p2align 2','base:'];
def directory(label, entries):
 a.extend([label+':','.long 0,0','.short 0,0,0,'+str(len(entries))]);
 for id,target,sub in entries:a.extend([f'.long {id}',f'.long {target}-base'+('+0x80000000' if sub else '')])
directory('root',[(3,'icons',1),(14,'groups',1)]);directory('icons',[(i,f'lang{i}',1) for i in range(1,8)]);directory('groups',[(1,'glang',1)])
for i in range(1,8):directory(f'lang{i}',[(1033,f'data{i}',0)])
directory('glang',[(1033,'gdata',0)])
for i in range(1,8):a.extend([f'data{i}:',f'.rva blob{i}',f'.long end{i}-blob{i},0,0'])
a.extend(['gdata:','.rva gblob','.long gend-gblob,0,0'])
for i in range(1,8):a.extend(['.p2align 2',f'blob{i}:',f'.incbin "icon{i}.png"',f'end{i}:'])
a.extend(['.p2align 2','gblob:','.incbin "group.bin"','gend:']);open('resource.s','w').write('\n'.join(a)+'\n')
