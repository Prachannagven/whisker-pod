"""Grid-based completion of open connections; KiCad DRC remains authoritative."""
from sexpr import *
from pathlib import Path
import numpy as np, scipy.ndimage as nd, json, math, heapq, uuid, re, sys
from PIL import Image,ImageDraw
P=Path('/tmp/whisker-pcb'); b=parse((P/'routed.kicad_pcb').read_text());report=json.loads((P/'routed-drc.json').read_text())
STEP=.025; X0=100.;Y0=100.;NX=2361;NY=397;layers=['F.Cu','In2.Cu','B.Cu'];L=3;N=NX*NY
canvas=[Image.new('I',(NX,NY)) for _ in layers];draw=[ImageDraw.Draw(im) for im in canvas]
names={int(n[1]):n[2] for n in ns(b,'net')};codes={v:k for k,v in names.items()}
def pt(x,y):return (round((x-X0)/STEP),round((y-Y0)/STEP))
def xy(p):return (p[0]*STEP+X0,p[1]*STEP+Y0)
def rotate(x,y,a):
 t=math.radians(a);return x*math.cos(t)+y*math.sin(t),-x*math.sin(t)+y*math.cos(t)
def disc(layer,x,y,r,code):
 q=pt(x,y);rr=r/STEP;draw[layer].ellipse((q[0]-rr,q[1]-rr,q[0]+rr,q[1]+rr),fill=code)
def line(layer,a,z,width,code):
 draw[layer].line([pt(*a),pt(*z)],fill=code,width=max(1,math.ceil(width/STEP)))
 disc(layer,*a,width/2,code);disc(layer,*z,width/2,code)
for f in ns(b,'footprint'):
 a=g(f,'at');fx,fy=map(float,a[1:3]);angle=float(a[3]) if len(a)>3 else 0
 for pad in ns(f,'pad'):
  pls=g(pad,'layers')[1:];ix=list(range(L)) if '*.Cu' in pls else [i for i,l in enumerate(layers) if l in pls]
  if not ix:continue
  pa=g(pad,'at');px,py=rotate(float(pa[1]),float(pa[2]),angle);px+=fx;py+=fy;rot=float(pa[3]) if len(pa)>3 else 0
  code=int(g(pad,'net',['_',999])[1]);w,h=map(float,g(pad,'size')[1:]);polys=[]
  if pad[2]=='np_thru_hole':code=999
  if pad[3]=='circle':
   for i in ix:disc(i,px,py,w/2,code)
   continue
  if pad[3]=='custom':
   for poly in ns(g(pad,'primitives'),'gr_poly'):
    polys.append([(float(q[1]),float(q[2])) for q in g(poly,'pts')[1:]])
  else:
   rad=min(w,h)*float(g(pad,'roundrect_rratio',['_',0])[1]) if pad[3]=='roundrect' else min(w,h)/2 if pad[3]=='oval' else 0
   if rad:
    points=[]
    for cx,cy,start in [(w/2-rad,h/2-rad,0),(-w/2+rad,h/2-rad,90),(-w/2+rad,-h/2+rad,180),(w/2-rad,-h/2+rad,270)]:
     for deg in range(start,start+91,15):
      t=math.radians(deg);points.append((cx+rad*math.cos(t),cy+rad*math.sin(t)))
    polys.append(points)
   else:polys.append([(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)])
  for poly in polys:
   points=[]
   for x,y in poly:
    x,y=rotate(x,y,rot);points.append(pt(px+x,py+y))
   for i in ix:draw[i].polygon(points,fill=code)
for t in ns(b,'segment'):
 if g(t,'layer')[1] in layers:line(layers.index(g(t,'layer')[1]),tuple(map(float,g(t,'start')[1:])),tuple(map(float,g(t,'end')[1:])),float(g(t,'width')[1]),int(g(t,'net')[1]))
for v in ns(b,'via'):
 for i in range(L):disc(i,*map(float,g(v,'at')[1:3]),float(g(v,'size')[1])/2,int(g(v,'net')[1]))
def endpoint(item,occ,code):
 desc=item['description'];x,y=pt(item['pos']['x'],item['pos']['y']);ls=[layers.index(l) for l in layers if 'on '+l in desc]
 if not ls:ls=list(range(L))
 opts=[]
 for l in ls:
  for dy in range(-8,9):
   for dx in range(-8,9):
    yy,xx=y+dy,x+dx
    if 0<=xx<NX and 0<=yy<NY and occ[l,yy,xx]==code:opts.append((dx*dx+dy*dy,l,yy,xx))
 if not opts:return None
 _,l,y,x=min(opts);return (l,y,x)
def addseg(a,z,l,w,code):
 if a==z:return
 b.append(['segment',['start',*a],['end',*z],['width',w],['layer',Q(layers[l])],['net',code],['uuid',str(uuid.uuid4())]])
 line(l,a,z,w,code)
def route(item):
 desc=item['items'][0]['description'];name=re.search(r'\[(.*?)\]',desc).group(1);code=codes[name];w=.25 if name in ['/VBUS','/VSYS','/VBAT','/+3V3'] else .1
 occ=np.array([np.array(im) for im in canvas]);a=endpoint(item['items'][0],occ,code);z=endpoint(item['items'][1],occ,code)
 if a is None or z is None:print('missing endpoint',name,flush=True);return False
 others=(occ!=0)&(occ!=code)
 d=np.array([nd.distance_transform_edt(~o)*STEP for o in others]);free=d>=.1+w/2+.015
 free[:,:9,:]=False;free[:,-9:,:]=False;free[:,:,:9]=False;free[:,:,-9:]=False
 # A via connects all copper layers; the reserved ground layer is cleared by zone fill.
 via=np.all(d>=.1+.225+.015,axis=0);via[:15,:]=False;via[-15:,:]=False;via[:,:15]=False;via[:,-15:]=False
 if name in ['/HSE_IN','/HSE_OUT','/LSE_IN','/LSE_OUT']:free[1:]=False;via[:]=False
 al,ay,ax=a;zl,zy,zx=z
 if not free[a] or not free[z]:print('blocked endpoint',name,a,z,flush=True);return False
 def idx(l,y,x):return l*N+y*NX+x
 start=idx(*a);end=idx(*z);dist=np.full(L*N,np.inf,dtype=np.float32);prev=np.full(L*N,-1,dtype=np.int32);dist[start]=0
 def heuristic(l,y,x):
  dx=abs(x-zx);dy=abs(y-zy);return max(dx,dy)+.41421356*min(dx,dy)+(18 if l!=zl else 0)
 heap=[(heuristic(*a),0,start)];closed=np.zeros(L*N,dtype=np.bool_);nodes=0
 moves=[(1,0,1),(-1,0,1),(0,1,1),(0,-1,1),(1,1,1.41421356),(1,-1,1.41421356),(-1,1,1.41421356),(-1,-1,1.41421356)]
 while heap:
  _,cost,u=heapq.heappop(heap)
  if closed[u]:continue
  if u==end:break
  closed[u]=True;nodes+=1
  l=u//N;y=(u%N)//NX;x=u%NX
  for dx,dy,step in moves:
   xx=x+dx;yy=y+dy
   if not(0<=xx<NX and 0<=yy<NY and free[l,yy,xx]):continue
   if dx and dy and not(free[l,y,xx] and free[l,yy,x]):continue
   v=idx(l,yy,xx);nc=cost+step
   if nc<dist[v]-.0001:dist[v]=nc;prev[v]=u;heapq.heappush(heap,(nc+heuristic(l,yy,xx),nc,v))
  if via[y,x]:
   for ll in range(L):
    if ll==l or not free[ll,y,x]:continue
    v=idx(ll,y,x);nc=cost+18
    if nc<dist[v]-.0001:dist[v]=nc;prev[v]=u;heapq.heappush(heap,(nc+heuristic(ll,y,x),nc,v))
  if nodes>1300000:break
 if prev[end]<0:print('NO PATH',name,'nodes',nodes,flush=True);return False
 path=[];u=end
 while u>=0:path.append((u//N,(u%N)//NX,u%NX));u=int(prev[u])
 path.reverse();last=path[0];anchor=last;direction=None
 for nxt in path[1:]:
  if nxt[0]!=last[0]:
   addseg(xy((anchor[2],anchor[1])),xy((last[2],last[1])),last[0],w,code)
   px,py=xy((last[2],last[1]));b.append(['via',['at',px,py],['size',.45],['drill',.2],['layers',Q('F.Cu'),Q('B.Cu')],['net',code],['uuid',str(uuid.uuid4())]])
   for i in range(L):disc(i,px,py,.225,code)
   anchor=nxt;direction=None
  else:
   dd=(nxt[1]-last[1],nxt[2]-last[2])
   if direction is not None and dd!=direction:
    addseg(xy((anchor[2],anchor[1])),xy((last[2],last[1])),last[0],w,code);anchor=last
   direction=dd
  last=nxt
 addseg(xy((anchor[2],anchor[1])),xy((last[2],last[1])),last[0],w,code)
 print('routed',name,len(path),'steps',nodes,'searched',flush=True);return True
for item in report['unconnected_items']:
 route(item);(P/'routed.kicad_pcb').write_text(emit(b))
