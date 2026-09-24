import re,json
class Q(str):pass
def parse(s):
 ts=re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+',s);stack=[];root=None
 for t in ts:
  if t=='(':
   v=[]
   if stack:stack[-1].append(v)
   else:root=v
   stack.append(v)
  elif t==')':stack.pop()
  else:stack[-1].append(Q(json.loads(t)) if t.startswith('"') else t)
 return root
def emit(n):
 if isinstance(n,list):return '('+' '.join(emit(x) for x in n)+')'
 return json.dumps(n) if isinstance(n,Q) else str(n)
def ns(n,k):return [x for x in n if isinstance(x,list) and x and x[0]==k]
def g(n,k,default=None):return next(iter(ns(n,k)),default)
def drop(n,*ks):n[:]=[x for x in n if not(isinstance(x,list) and x and x[0] in ks)]
