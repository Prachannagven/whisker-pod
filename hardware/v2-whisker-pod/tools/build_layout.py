"""Rebuild prototype placement and Specctra routing input from an exported XML netlist."""
from pathlib import Path
import xml.etree.ElementTree as ET, math, uuid, sys, json
from sexpr import *
BASE=Path(__file__).resolve().parents[1]/'v2-whisker-pod'
OUT=Path('/tmp/whisker-pcb')
root=ET.parse(OUT/'net.xml')
nets={int(n.get('code')):n.get('name') for n in root.findall('.//nets/net')}
pinnet={(v.get('ref'),v.get('pin')):int(n.get('code')) for n in root.findall('.//nets/net') for v in n.findall('node')}
# Board coordinates mm. B denotes bottom assembly. All others top.
pos={
'U2':(101.6,104.95,-90),'U9':(106,105,90),'U3':(114,105,0),'U1':(118.8,105,0),
'U7':(127,104.95,0),'U5':(138,104.95,0),'U4':(146,103,0),'U6':(152,103,0),'U10':(152,107,0),'U8':(157.4,105,90),
'Y1':(122,102,0),'Y2':(122,105,0),
'C1':(110,102,90),'C2':(117,102,90),'C10':(113,108.6,0),'C3':(118.8,102,90),'C4':(118.8,107.5,90),
'C5':(128.5,102,0,'B'),'C6':(125.5,107.5,0,'B'),'C7':(129.5,106.5,0,'B'),'C8':(124.5,102.5,0,'B'),
'C9':(139,105,0,'B'),'C11':(121.8,107.9,90),'C12':(121.8,109,0),'C13':(120.5,106.8,0),
'FB1':(121,108.8,0,'B'),'C14':(144,102,90,'B'),'C15':(143.2,103.4,90),'C16':(143.2,102,90),
'C17':(149.5,102,90),'C18':(149.5,104,90),'C19':(123,104,0,'B'),
'C20':(120.6,105.3,90),'C21':(122,106.6,0),'C22':(156.2,108.6,0),
'C23':(153.5,105.5,0),'C24':(123,107,0,'B'),'C25':(121,100.9,0),'C26':(121.2,102.9,0),'C27':(127,105,0,'B'),
'C28':(105.5,108.6,0),'R1':(123,106,90,'B'),'R6':(124,108,90,'B'),
'R2':(104,104,0,'B'),'R3':(114.5,102,90),'R4':(113.7,102,90),'R5':(115,108,90),
'R8':(148,106.5,0),'R9':(148,107.5,0),'R10':(142,106.4,0,'B'),'R11':(142,107.4,0,'B'),
'R12':(126,108.8,0,'B'),'R13':(144,105,90),'R14':(132.5,104.3,90),
'R15':(130,101.8,0,'B'),'R16':(129,102.7,0,'B'),'R17':(127.5,102.7,0,'B'),
'R18':(118,104,90,'B'),'R19':(119,104,90,'B'),'R20':(118,106,90,'B'),'R21':(119,106,90,'B'),
'R22':(130,104,90,'B'),'R23':(109,108.5,0),'R24':(108,107.5,90),'R25':(107,108.5,0),'R26':(105,108.6,0,'B'),
'R27':(116,106.5,90,'B'),
'TP1':(104,101.5,0),'TP2':(106,101.5,0),'TP3':(108,101.5,0),
'TP4':(132.5,102.2,0),'TP5':(134,101.3,0,'B'),'TP9':(136,101.3,0,'B'),'TP10':(138,101.3,0,'B'),
'TP11':(132.5,107.4,0),'TP15':(134,108.4,0,'B'),'TP12':(110,104.8,0),'TP13':(110,106.8,0),'TP14':(113,101,0,'B'),
}
def uid():return str(uuid.uuid4())
def swaplayer(s):return 'B.'+s[2:] if s.startswith('F.') else 'F.'+s[2:] if s.startswith('B.') else s
def flip(n):
 # Mirror footprint's local X, including custom primitive coordinates.
 if not isinstance(n,list):return
 if n and n[0] in ['at','start','end','center','xy','mid'] and len(n)>2:
  n[1]=str(-float(n[1]))
  if n[0]=='at' and len(n)>3:n[3]=str(-float(n[3]))
 if n and n[0] in ['layer','layers']:
  n[1:]=[Q(swaplayer(x)) for x in n[1:]]
 for x in n:flip(x)
def rot(x,y,a):
 a=math.radians(a);return (x*math.cos(a)+y*math.sin(a),-x*math.sin(a)+y*math.cos(a))
board=parse('(kicad_pcb (version 20241229) (generator "pcbnew") (general (thickness 1.0)) (paper "A4") (layers (0 "F.Cu" signal) (1 "In1.Cu" power) (2 "In2.Cu" signal) (31 "B.Cu" signal) (36 "B.SilkS" user "b.silkscreen") (37 "F.SilkS" user "f.silkscreen") (38 "B.Mask" user) (39 "F.Mask" user) (34 "B.Paste" user) (35 "F.Paste" user) (40 "Dwgs.User" user) (41 "Cmts.User" user) (44 "Edge.Cuts" user) (46 "B.CrtYd" user) (47 "F.CrtYd" user) (48 "B.Fab" user) (49 "F.Fab" user)) (setup (pad_to_mask_clearance 0)))')
for code,name in nets.items():board.append(['net',str(code),Q(name)])
board.append(parse('(gr_rect (start 100 100) (end 159 109.9) (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts"))'))
footprints=[]
for c in root.findall('.//components/comp'):
 ref=c.get('ref');lib=c.findtext('footprint');ln,fn=lib.split(':');p=BASE/'whisker-pod-library/whisker-pod.pretty' if ln=='whisker-pod' else Path('/usr/share/kicad/footprints')/(ln+'.pretty')
 f=parse((p/(fn+'.kicad_mod')).read_text());f[0]='footprint';f[1]=Q(lib)
 drop(f,'version','generator','generator_version','tedit','uuid','at','path','property','fp_text')
 # Imported USB drawing contains an open body outline on Edge.Cuts; mechanical drawing only.
 for n in f:
  if isinstance(n,list) and g(n,'layer') and g(n,'layer')[1]=='Edge.Cuts':g(n,'layer')[1]=Q('Dwgs.User')
 # Bottom-port microphone acoustic opening is non-plated.
 if ref=='U4':
  for pad in ns(f,'pad'):
   if not pad[1]:pad[2]='np_thru_hole';g(pad,'layers')[1:]=[Q('*.Cu'),Q('*.Mask')]
 if ref=='U8':
  drop(f,'fp_arc')
  f[:]=[n for n in f if not(isinstance(n,list) and g(n,'layer') and g(n,'layer')[1]=='F.CrtYd')]
  f.append(parse('(fp_rect (start -2.8 -1.7) (end 2.8 3.65) (stroke (width 0.05) (type solid)) (fill none) (layer F.CrtYd))'))
 x,y,a,*side=pos[ref];bottom=bool(side)
 if bottom:flip(f)
 g(f,'layer')[1]=Q('B.Cu' if bottom else 'F.Cu')
 f += [['at',x,y,a],['uuid',uid()],['path',Q(c.findtext('sheetpath/@tstamps') or '/')]] if False else [['at',x,y,a],['uuid',uid()],['path',Q('/'+c.findtext('tstamps'))]]
 for key,value in [('Reference',ref),('Value',c.findtext('value'))]:
  f.append(['property',Q(key),Q(value),['at','0','0',a],['layer',Q('B.Fab' if bottom else 'F.Fab')],['effects',['font',['size','.6','.6'],['thickness','.1']]]])
 if c.find('property[@name="dnp"]') is not None:
  attr=g(f,'attr')
  if attr is None:f.append(['attr','dnp'])
  elif 'dnp' not in attr:attr.append('dnp')
 for pad in ns(f,'pad'):
  at=g(pad,'at');pa=float(at[3]) if len(at)>3 else 0
  at[3:]=[str(pa+a)]
  code=pinnet.get((ref,str(pad[1])),0)
  drop(pad,'net','uuid')
  if code:pad.append(['net',code,Q(nets[code])])
 f.append(['attr','through_hole' if ref.startswith('TP') or ref=='U8' else 'smd']) if not g(f,'attr') else None
 for n in f:
  if isinstance(n,list) and g(n,'layer') and str(g(n,'layer')[1]).endswith('SilkS'):g(n,'layer')[1]=Q('B.Fab' if bottom else 'F.Fab')
 for pr in ns(f,'property'):
  if bottom:g(pr,'effects').append(['justify','mirror'])
 atnode=g(f,'at');drop(f,'at');f.insert(3,atnode)
 board.append(f);footprints.append((ref,f))
(OUT/'placed.kicad_pcb').write_text(emit(board))
# Specctra in um; give each physical pad a unique number, including repeated EP/mic pads.
scale=1000
fmt=lambda v: f'{v*scale:.3f}'
layers=['F.Cu','In1.Cu','In2.Cu','B.Cu']
structure=' '.join(f'(layer {l} (type signal) (property (index {i})))' for i,l in enumerate(layers))
structure+=' (boundary (rect pcb 100000 -109900 159000 -100000)) (via VIA) (rule (width 100) (clearance 100))'
placements=[];images=[];stacks=[];netpins={k:[] for k in nets}
for ref,f in footprints:
 x,y,a,*side=pos[ref];pins=[]
 for i,pad in enumerate(ns(f,'pad')):
  at=g(pad,'at');px,py=rot(float(at[1]),float(at[2]),a);pa=float(at[3]);w,h=map(float,g(pad,'size')[1:]);code=pinnet.get((ref,str(pad[1])),0)
  pname=f'P{i}';ps=f'{ref}_{pname}';pls=g(pad,'layers')[1:];pls=layers if '*.Cu' in pls else [z for z in pls if z in layers]
  if not pls:continue
  shapes=[]
  for layer in pls:
   if pad[3]=='custom':
    prim=g(pad,'primitives');poly=g(prim,'gr_poly') if prim else None
    if poly:
     pts=[]
     for pt in g(poly,'pts')[1:]:
      xx,yy=rot(float(pt[1]),float(pt[2]),pa);pts.extend([fmt(xx),fmt(-yy)])
     shapes.append(f'(shape (polygon {layer} 0 '+ ' '.join(pts)+'))')
     continue
   if pad[3]=='circle':shapes.append(f'(shape (circle {layer} {fmt(w)}))')
   else:
    radius=min(w,h)*float(g(pad,'roundrect_rratio',['_',0])[1]) if pad[3]=='roundrect' else min(w,h)/2 if pad[3]=='oval' else 0
    points=[]
    if radius:
     for cx,cy,start in [(w/2-radius,h/2-radius,0),(-w/2+radius,h/2-radius,90),(-w/2+radius,-h/2+radius,180),(w/2-radius,-h/2+radius,270)]:
      for deg in range(start,start+91,15):
       t=math.radians(deg);points.append((cx+radius*math.cos(t),cy+radius*math.sin(t)))
    else:points=[(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]
    coords=[]
    for xx,yy in points:
     xx,yy=rot(xx,yy,pa);coords += [fmt(xx),fmt(-yy)]
    shapes.append(f'(shape (polygon {layer} 0 '+ ' '.join(coords)+'))')
  stacks.append(f'(padstack {ps} '+ ' '.join(shapes)+' (attach off))')
  pins.append(f'(pin {ps} {pname} {fmt(px)} {fmt(-py)})')
  if code:netpins[code].append(f'{ref}-{pname}')
 images.append(f'(image {ref} '+ ' '.join(pins)+')')
 placements.append(f'(component {ref} (place {ref} {fmt(x)} {fmt(-y)} front 0))')
stacks.append('(padstack VIA '+ ' '.join(f'(shape (circle {l} 450))' for l in layers)+' (attach off))')
network=' '.join(f'(net "{name}" (pins '+ ' '.join(netpins[code])+'))' for code,name in nets.items() if netpins[code])
groups={'default':[], 'power':[], 'quiet':[]}
for name in nets.values():
 group='power' if name in ['/VBUS','/VSYS','/VBAT','/+3V3'] else 'quiet' if name in ['/LSE_IN','/LSE_OUT','/HSE_IN','/HSE_OUT'] else 'default'
 groups[group].append(name)
for group,names in groups.items():
 width=250 if group=='power' else 100
 use='F.Cu' if group=='quiet' else 'F.Cu In2.Cu B.Cu'
 network+=' (class '+group+' '+ ' '.join('"'+v+'"' for v in names)+f' (circuit (use_via VIA) (use_layer {use})) (rule (width {width}) (clearance 100)))'
dsn='(pcb whisker (parser (string_quote ") (space_in_quoted_tokens on)) (resolution um 10) (unit um) (structure '+structure+') (placement '+' '.join(placements)+') (library '+' '.join(images+stacks)+') (network '+network+') (wiring))'
(OUT/'layout.dsn').write_text(dsn)
(OUT/'nets.json').write_text(json.dumps(nets))
print('Placed',len(footprints),'footprints; nets',len(nets))
