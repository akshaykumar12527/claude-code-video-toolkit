"""Timeline positions. usage: place.py <project dir> <key> <section start s>. Reads work/plan.json, work/texts.json and the .map.json of the cut"""
import json,os,sys
R=os.path.expanduser(sys.argv[1]);k=sys.argv[2];off=float(sys.argv[3])
P=json.load(open(R+"/work/plan.json"))[k];T=json.load(open(R+"/work/texts.json"));M=json.load(open(f"{R}/aroll/{k}_clean_v1.mp4.map.json"))
def L(s):
    for t,a,b in M:
        if a<=s<=b:return t+s-a
    raise SystemExit(f"{k}: {s} not in cut")
g=lambda s:round(round((off+L(s))*30)/30,3)
ov=[]
for i,(f,a) in enumerate(P["rev"][1]):ov.append((f"reveal{i+1}",g(P["rev"][0]),4.0,min(2,a)))
sp=[]
for i,(s,f,a,d) in enumerate(P["panels"]):
    t=g(s);d=round(round(d*30)/30,3);ov.append((f"panel{i+1}",t,d,2.0));sp+=[t,round(t+d,3)]
pr=g(P["price"]);ov.append(("price",pr,7,0))
for n,t,d,h in ov:print(f"{n:8} start {t:8.3f} dur {d:.3f} in {h:.3f} out {h+d:.3f}")
print("splits",sp)
w=sorted([(t,t+d,n) for n,t,d,h in ov if n not in("reveal2","reveal3")])
for x,y in zip(w,w[1:]):
    if y[0]<x[1]-0.01:print("!! overlap",x,y)
print("title",round(off+0.1,2),T["titles"][k]);prev=off+6.1
for s,x in T["call"][k]:
    t=max(g(s),round(prev+.1,2));late=t-g(s);prev=t+4
    print(f"text {t:.2f} {x}"+(f"   (late {late:.1f})" if late>1.5 else ""))
