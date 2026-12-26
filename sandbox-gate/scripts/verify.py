# Checks a node log against Gate's REST candles and an independently recorded websocket tape. No Bytex code.
# usage: verify.py <node.log> <control.jsonl> <gate-ws.jsonl.gz> <YYYY-MM-DD> [observer.log]
import sys,re,json,gzip,urllib.request,bisect
from decimal import Decimal as D, ROUND_HALF_EVEN
from datetime import datetime,timezone
log,ctl,tape,day=sys.argv[1:5]; lines=open(log).read().splitlines()
def ts(hms): return datetime.fromisoformat(f"{day}T{hms}+00:00").timestamp()
start=ts(next(l for l in lines if 'running with 1 strategies' in l)[:12]); stop=ts(next((l for l in lines if 'Stopping trading node' in l),lines[-1])[:12])
hb=[(ts(l[:12]),int(re.search(r'data (\d+)',l)[1])) for l in lines if 'Heartbeat' in l]
print(f"heartbeats {len(hb)}, data {hb[0][1]} -> {hb[-1][1]}, strictly rising {all(a[1]<b[1] for a,b in zip(hb,hb[1:]))}, largest gap {max(b[0]-a[0] for a,b in zip(hb,hb[1:])):.3f}s")
print("warn/fail/crit lines:",[l for l in lines if re.search(r' (warn|fail|crit): ',l)])
c={}; a=int(start)//60*60; e=int(stop)
while a<e:
    u=f"https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=BTC_USDT&interval=1m&from={a}&to={min(a+59940,e)}"
    for r in json.load(urllib.request.urlopen(u)): c[int(r[0])]=dict(o=D(r[5]),h=D(r[3]),l=D(r[4]),c=D(r[2]),v=D(r[6]),done=r[7])
    a+=60000
if len(sys.argv)>5:
    n=bad=0
    for l in open(sys.argv[5]):
        m=re.search(r'Bar (\d+) O (\S+) H (\S+) L (\S+) C (\S+) V (\S+) \| quote (\S+)/(\S+) at',l)
        if not m: continue
        k=c.get(int(m[1])//10**9-60)
        if not k or k['done']!='true': continue
        n+=1; got=[D(x) for x in m.groups()[1:6]]
        if got!=[k['o'],k['h'],k['l'],k['c'],k['v']]: bad+=1; print("  bar differs",m[0],k)
    print(f"computed candles vs Gate REST 1m: {n} compared, {n-bad} equal on O/H/L/C/V")
# rule
f=s=None; k1,k2=D(2)/6,D(2)/14; n=0; flat=True; want=[]
for t in sorted(c):
    if t<start or t+60>stop: continue  # the engine drops the window it joined halfway
    p=c[t]['c']; n+=1
    f=p if f is None else f+k1*(p-f); s=p if s is None else s+k2*(p-s)
    if n<13: continue
    if f>s and flat: want.append((t+60,'Buy',f-s)); flat=False
    elif f<s and not flat: want.append((t+60,'Sell',f-s)); flat=True
fills=[]
for l in lines:
    m=re.search(r'OrderFilled\((\S+), (Buy|Sell) (\S+) @ (\S+), commission=(\S+) USDT, (\w+)\)',l)
    if m: fills.append((ts(l[:12]),m[1],m[2],D(m[3]),D(m[4]),D(m[5]),m[6]))
orders={}
for x in fills: orders.setdefault(x[1],[]).append(x)
for x in [l for l in lines if 'OrderSubmitted' in l]: pass
got=[(round(v[0][0]),v[0][2]) for v in orders.values()]
print(f"fills {len(fills)} in {len(orders)} orders; EMA replay on Gate closes over {n} candles wants {len(want)} orders")
print("  replay:",[(datetime.fromtimestamp(t,timezone.utc).strftime('%H:%M'),d,str(g.quantize(D('.001')))) for t,d,g in want])
print("  node:  ",[(datetime.fromtimestamp(t,timezone.utc).strftime('%H:%M:%S'),d) for t,d in got])
# money
usdt,btc,fees,gross,feebad=D(100000),D(1),D(0),D(0),0
for t,o,d,q,p,cm,_ in fills:
    if (q*p*D('0.002')).quantize(D('1e-8'),ROUND_HALF_EVEN)!=cm: feebad+=1; print("  fee differs",o,q,p,cm)
    sg=1 if d=='Buy' else -1; btc+=sg*q; usdt-=sg*q*p+cm; gross-=sg*q*p; fees+=cm
print(f"fees equal to 0.2% of notional: {len(fills)-feebad}/{len(fills)}; ledger: {usdt} USDT {btc} BTC, trades {gross}, fees {fees}")
acc=[json.loads(l)['m'] for l in open(ctl) if '"channel":"account"' in l]
if acc: print("node's last account state:",[(b['total'],'locked '+b['locked']) for b in acc[-1]['payload']['data']['balances']])
# book and prices
books=[];trades=[];err=0
try:
    for l in gzip.open(tape,'rt'):
        if not l.strip(): continue
        try: j=json.loads(l)
        except ValueError: continue
        if 'error' in j: err+=1; continue
        m=j['m']
        if m.get('event')!='update': continue
        r=m['result']
        if m['channel']=='spot.order_book': books.append((j['rx']/1e9,r))
        else: trades.append((float(r['create_time_ms'])/1e3,D(r['price'])))
except EOFError: pass
print(f"tape: {len(trades)} trades, {len(books)} book snapshots, {err} errors")
rx=[b[0] for b in books]; hit=0
for t,o,d,q,p,cm,_ in fills:
    i=bisect.bisect(rx,t+.05); side='asks' if d=='Buy' else 'bids'
    near=[b for b in books[max(0,i-20):i] ]
    m=[b for b in near if any(D(x[0])==p and D(x[1])>=q for x in b[1][side])]
    hit+=bool(m); b=near[-1][1] if near else None
    print(f"  {datetime.fromtimestamp(t,timezone.utc).strftime('%H:%M:%S.%f')[:-3]} {d} {q} @ {p}: recorded best {b['bids'][0][0]}/{b['asks'][0][0]}, level with enough size in last 2s: {'yes' if m else 'NO'}" if b else f"  {t} no book")
print(f"fills found in the recorded book: {hit}/{len(fills)}")
