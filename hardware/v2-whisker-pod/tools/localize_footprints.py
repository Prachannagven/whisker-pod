"""Localize the layout's reviewed footprints without changing copper geometries."""
from pathlib import Path
import copy,sys
from sexpr import *
BASE=Path(__file__).resolve().parents[1]/'v2-whisker-pod'
p=Path(sys.argv[1]);b=parse(p.read_text());libdir=BASE/'whisker-layout.pretty';libdir.mkdir(exist_ok=True)
def flip(n):
 if not isinstance(n,list):return
 if n and n[0] in ['at','start','end','center','xy','mid'] and len(n)>2:
  n[1]=str(-float(n[1]))
  if n[0]=='at' and len(n)>3:n[3]=str(-float(n[3]))
 if n and n[0] in ['layer','layers']:n[1:]=[Q('B.'+s[2:] if s.startswith('F.') else 'F.'+s[2:] if s.startswith('B.') else s) for s in n[1:]]
 for x in n:flip(x)
mapping={}
for f in ns(b,'footprint'):
 old=f[1];name=old.split(':')[1];new='whisker-layout:'+name;mapping[old]=new;f[1]=Q(new)
 if (libdir/(name+'.kicad_mod')).exists():continue
 l=copy.deepcopy(f);l[1]=Q(name);angle=float(g(l,'at')[3]) if len(g(l,'at'))>3 else 0;bottom=g(l,'layer')[1]=='B.Cu'
 for n in ns(l,'pad')+ns(l,'property'):
  at=g(n,'at')
  if at and len(at)>3:at[3]=str(float(at[3])-angle)
  drop(n,'net','uuid')
 for pr in ns(l,'property'):
  if pr[1]=='Reference':pr[2]=Q('REF**')
  if pr[1]=='Value':pr[2]=Q(name)
  ef=g(pr,'effects')
  if ef:drop(ef,'justify')
 if bottom:flip(l)
 drop(l,'at','path','uuid','sheetname','sheetfile')
 attr=g(l,'attr')
 if attr and 'dnp' in attr:attr.remove('dnp')
 l.insert(2,['version','20241229']);l.insert(3,['generator',Q('pcbnew')])
 (libdir/(name+'.kicad_mod')).write_text(emit(l)+'\n')
p.write_text(emit(b)+'\n')
t=BASE/'fp-lib-table';r=parse(t.read_text());r[:]=[n for n in r if not(isinstance(n,list) and n[0]=='lib' and g(n,'name')[1]=='whisker-layout')];r.append(parse('(lib (name "whisker-layout") (type "KiCad") (uri "${KIPRJMOD}/whisker-layout.pretty") (options "") (descr "Local PCB land patterns and assembly graphics"))'));t.write_text(emit(r)+'\n')
sch=BASE/'v2-whisker-pod.kicad_sch';s=sch.read_text()
for old,new in mapping.items():s=s.replace('"'+old+'"','"'+new+'"')
sch.write_text(s)
print('Localized',len(mapping),'footprint types')
