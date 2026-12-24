import subprocess,sys
p=sys.argv[1]; X=int(sys.argv[2]) if len(sys.argv)>2 else 300
w,h=map(int,subprocess.run(['magick','identify','-format','%w %h',p],capture_output=True,text=True).stdout.split())
d=subprocess.run(['magick',p,'-depth','8','rgb:-'],capture_output=True).stdout
px=lambda x,y: d[(y*w+x)*3:(y*w+x)*3+3].hex()
ys=[y for y in range(h) if px(X,y)=='ffffe1']
y0=ys[0]-1; y1=ys[-1]+1
xs=[x for x in range(w) if px(x,y0+3)=='ffffe1']; x0=xs[0]-1; x1=xs[-1]+1
print('box',x0,y0,x1,y1,'w',x1-x0+1,'h',y1-y0+1,'border',px(x0,y0+5),px(x0+5,y0))
ink=[(x,y) for y in range(y0+1,y1) for x in range(x0+1,x1) if px(x,y)=='000000']
print('ink rows',min(i[1] for i in ink)-y0, max(i[1] for i in ink)-y0, 'ink col left',min(i[0] for i in ink)-x0,'right gap', x1-max(i[0] for i in ink))
