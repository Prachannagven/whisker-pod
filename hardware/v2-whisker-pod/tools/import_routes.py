"""Import Specctra copper into the generated placement; add ground pours."""
from pathlib import Path
import json,sys,uuid
from sexpr import *
p=Path('/tmp/whisker-pcb');b=parse((p/'placed.kicad_pcb').read_text());s=parse(Path(sys.argv[1]).read_text());codes={v:int(k) for k,v in json.loads((p/'nets.json').read_text()).items()}
routes=g(s,'routes');wire=g(routes,'network_out');res=g(routes,'resolution');factor=float(res[2]) if res else 10
# Session um coordinates have units scaled by resolution.
scale=1000*factor
layers={};count=0
for n in ns(wire,'net'):
 code=codes[n[1]]
 for w in ns(n,'wire'):
  path=g(w,'path');layer=path[1];width=float(path[2])/scale;points=[(float(path[i])/scale,-float(path[i+1])/scale) for i in range(3,len(path),2)]
  for a,z in zip(points,points[1:]):
   b.append(['segment',['start',*a],['end',*z],['width',width],['layer',Q(layer)],['net',code],['uuid',str(uuid.uuid4())]])
   layers[layer]=layers.get(layer,0)+1;count+=1
 for v in ns(n,'via'):
  b.append(['via',['at',float(v[2])/scale,-float(v[3])/scale],['size',.45],['drill',.2],['layers',Q('F.Cu'),Q('B.Cu')],['net',code],['uuid',str(uuid.uuid4())]])
# Solid inner reference plane; outer/second-inner pours supply local ground returns.
for layer in ['F.Cu','In1.Cu','In2.Cu','B.Cu']:
 b.append(['zone',['net',codes['/GND']],['net_name',Q('/GND')],['layer',Q(layer)],['uuid',str(uuid.uuid4())],['hatch','edge',.5],['connect_pads','yes',['clearance',.15]],['min_thickness',.1],['fill','yes',['thermal_gap',.2],['thermal_bridge_width',.2]],['polygon',['pts',['xy',100.15,100.15],['xy',158.85,100.15],['xy',158.85,109.75],['xy',100.15,109.75]]]])
(p/'routed.kicad_pcb').write_text(emit(b));print('Imported segments',count,'layers',layers,'resolution',res)
