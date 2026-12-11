import re
class Sym(str): pass
def parse(text):
    tok=re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+')
    stack=[[]]
    for m in tok.finditer(text):
        t=m.group(0)
        if t=='(':
            stack.append([])
        elif t==')':
            x=stack.pop(); stack[-1].append(x)
        elif t[0]=='"':
            stack[-1].append(t[1:-1].replace('\\n','\n').replace('\\"','"').replace('\\\\','\\'))
        else:
            stack[-1].append(Sym(t))
    return stack[0]
def dump(x,ind=0):
    if isinstance(x,list):
        if not x: return "()"
        simple=all(not isinstance(i,list) for i in x)
        if simple and len(x)<12:
            return "("+" ".join(dump(i) for i in x)+")"
        s="("+dump(x[0])
        for i in x[1:]:
            if isinstance(i,list): s+="\n"+"\t"*(ind+1)+dump(i,ind+1)
            else: s+=" "+dump(i)
        return s+"\n"+"\t"*ind+")"
    if isinstance(x,Sym): return str(x)
    if isinstance(x,bool): return "yes" if x else "no"
    if isinstance(x,(int,float)):
        if isinstance(x,float):
            s=f"{x:.4f}".rstrip("0").rstrip(".")
            return s if s not in ("-0","") else "0"
        return str(x)
    return '"'+str(x).replace('\\','\\\\').replace('"','\\"').replace('\n','\\n')+'"'
def find(x,key):
    return [i for i in x if isinstance(i,list) and i and i[0]==key]
def find1(x,key):
    r=find(x,key); return r[0] if r else None
