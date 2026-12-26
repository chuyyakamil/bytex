# Extra checks on top of verify.py: groups of differing candles, tape against REST, node B, position PnL.
import sys,re,json,gzip,urllib.request
from decimal import Decimal as D
from datetime import datetime,timezone
from collections import defaultdict
day='2026-12-26'
hm=lambda t:datetime.fromtimestamp(t,timezone.utc).strftime('%H:%M')
def ts(s): return datetime.fromisoformat(f"{day}T{s}+00:00").timestamp()
c={}
a=int(ts('11:40:00.000'))
u=f"https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=BTC_USDT&interval=1m&from={a}&to={a+60*200}"
for r in json.load(urllib.request.urlopen(u)): c[int(r[0])]=[D(r[5]),D(r[3]),D(r[4]),D(r[2]),D(r[6])]
bars={}
for l in open('node-b.log'):
    m=re.search(r'Bar (\d+) O (\S+) H (\S+) L (\S+) C (\S+) V (\S+) \|',l)
    if m: bars[int(m[1])//10**9-60]=[D(x) for x in m.groups()[1:]]
bad=[t for t in sorted(bars) if bars[t]!=c[t]]
ks=sorted(bars); print("candles",len(ks),hm(ks[0]),"to",hm(ks[-1]),"missing minutes",[hm(t) for t in range(ks[0],ks[-1],60) if t not in bars],"zero-volume REST rows",[hm(t) for t in c if c[t][4]==0])
print("equal",len(ks)-len(bad),"different",len(bad),"close differs",sum(bars[t][3]!=c[t][3] for t in bad),"max close gap",max(abs(bars[t][3]-c[t][3]) for t in bad))
g=[]
for t in bad:
    if g and g[-1][-1]==t-60: g[-1].append(t)
    else: g.append([t])
for x in g:
    n=sum(bars[t][4] for t in x); r=sum(c[t][4] for t in x)
    print(f"  {hm(x[0])}..{hm(x[-1])} {len(x)} candles, volume node {n} gate {r} diff {n-r}, close gaps {[str(bars[t][3]-c[t][3]) for t in x]}")
print("total volume over all compared candles: node",sum(bars[t][4] for t in ks),"gate",sum(c[t][4] for t in ks))
tape=defaultdict(list); seen=set()
try:
    for l in gzip.open('gate-ws.jsonl.gz','rt'):
        j=json.loads(l)
        m=j.get('m') or {}; r=m.get('result') or {}
        if m.get('channel')!='spot.trades' or 'create_time_ms' not in r or r['id'] in seen: continue
        seen.add(r['id']); tape[int(float(r['create_time_ms'])/1000)//60*60].append((float(r['create_time_ms']),r['id'],D(r['price']),D(r['amount'])))
except EOFError: print("tape still open")
ok=0; mm=[]
for t in ks:
    v=sorted(tape[t]); 
    if v and [v[0][2],max(x[2] for x in v),min(x[2] for x in v),v[-1][2],sum(x[3] for x in v)]==c[t]: ok+=1
    else: mm.append(hm(t))
print(f"recorder trades grouped by exchange time equal Gate REST: {ok}/{len(ks)}, not equal {mm}")
def fills(f):
    o={}
    for l in open(f):
        m=re.search(r'OrderFilled\((\S+), (Buy|Sell) (\S+) @ (\S+), commission=(\S+) USDT',l)
        if m: o.setdefault(m[1],[l[:12],m[2],[]])[2].append((D(m[3]),D(m[4]),D(m[5])))
    return list(o.values())
A,B=fills('node-a.log'),fills('node-b.log')
def replay(first):
    f=s=None;n=0;flat=True;w=[]
    for t in sorted(bars):
        if t<first: continue
        p=bars[t][3]; n+=1
        f=p if f is None else f+D(2)/6*(p-f); s=p if s is None else s+D(2)/14*(p-s)
        if n<13: continue
        if f>s and flat: w.append((t+60,'Buy'));flat=False
        elif f<s and not flat: w.append((t+60,'Sell'));flat=True
    return w
rb=replay(min(bars)); gb=[(round(ts(o[0])),o[1]) for o in B][:-1]  # the last order is the strategy closing on stop
print("node B orders",len(B),"fills",sum(len(o[2]) for o in B),"replay on its own candles equal",rb==gb)
ka={(o[0][:5] if o[0][6]!='5' else hm(round(ts(o[0]))),o[1]):o for o in A}; kb={(hm(round(ts(o[0]))),o[1]):o for o in B}; ka={(hm(round(ts(o[0]))),o[1]):o for o in A}
print("orders only in A",sorted(set(ka)-set(kb)),"only in B",sorted(set(kb)-set(ka)),"shared",len(set(ka)&set(kb)),"identical fills",sum(ka[k][2]==kb[k][2] for k in set(ka)&set(kb)))
for name,o in (('A',A),('B',B)):
    net=fee=D(0);q=D(0);w=n=0;cost=D(0)
    for _,s,fs in o:
        val=sum(x[0]*x[1] for x in fs); fee+=sum(x[2] for x in fs)
        assert sum(x[0] for x in fs)==D('0.01')
        if s=='Buy': cost=val;q=D('.01')
        else: net+=val-cost;q=D(0);n+=1;w+=val>cost
    print(f"node {name}: round trips {n}, gross {net}, winners before fees {w}, fees {fee}, open {q} at cost {cost if q else 0}")
# Is every node candle one unbroken slice of Gate's own trade list?
gap=int(ts('12:09:00.000')); page=1
while True:
    r=json.load(urllib.request.urlopen(f"https://api.gateio.ws/api/v4/spot/trades?currency_pair=BTC_USDT&from={gap}&to={gap+300}&limit=1000&page={page}"))
    for x in r:
        if int(x['id']) not in {int(i) for i in seen}:
            seen.add(int(x['id'])); tape[int(float(x['create_time_ms'])/1000)//60*60].append((float(x['create_time_ms']),int(x['id']),D(x['price']),D(x['amount'])))
    if len(r)<1000: break
    page+=1
ok=sum(1 for t in ks if (v:=sorted(tape[t],key=lambda x:x[1])) and [v[0][2],max(x[2] for x in v),min(x[2] for x in v),v[-1][2],sum(x[3] for x in v)]==c[t])
print(f"with the recorder's gap filled from REST trades: {ok}/{len(ks)} minutes equal")
al=sorted((x for t in tape for x in tape[t] if t>=ks[0]),key=lambda x:x[1])
i=0; good=0; late=[]
for t in ks:
    j=i; v=D(0)
    while j<len(al) and v<bars[t][4]: v+=al[j][3]; j+=1
    s=al[i:j]
    if s and v==bars[t][4] and [s[0][2],max(x[2] for x in s),min(x[2] for x in s),s[-1][2]]==bars[t][:4]: good+=1
    else: print("  not a slice",hm(t),v,bars[t])
    if j<len(al): late.append(((t+60)-al[j][0]/1e3,hm(t)))
    i=j
print(f"node candles that are an unbroken slice of Gate's trades by id: {good}/{len(ks)}; first trade left for the next candle was stamped up to {max(late)[0]:.2f}s before the close at {max(late)[1]}; outside 12:09-12:16 up to {max(x for x in late if not '12:09'<=x[1]<='12:16')[0]:.2f}s")
