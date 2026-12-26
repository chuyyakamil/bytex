# Polls the just-closed 1m candle of every delivery contract at fixed delays after the close and checks its volume against the trades.
import json,sys,time,urllib.request,concurrent.futures as cf
C=[x['name'] for x in json.load(urllib.request.urlopen('https://api.gateio.ws/api/v4/delivery/usdt/contracts'))]; OFF=[2,4,6,8,10,12,15,20,25,30,40,50]; N=int(sys.argv[1]); B='https://api.gateio.ws/api/v4/'
def j(u): return json.load(urllib.request.urlopen(urllib.request.Request(B+u,headers={'X-Gate-Size-Decimal':'1'}),timeout=10))
def g(c,t):
    try: return next((float(x['v']) for x in j(f'delivery/usdt/candlesticks?contract={c}&interval=1m&from={t}&to={t+59}') if x['t']==t),None)
    except Exception as e: return str(e)
a=time.time(); skew=j('spot/time')['server_time']/1000-(a+time.time())/2
now=lambda:time.time()+skew
p=cf.ThreadPoolExecutor(10); R={}; t0=int(now()//60*60); t=t0
for k in range(N):
    for o in OFF:
        time.sleep(max(0,t+60+o-now())); R[t,o]=dict(zip(C,p.map(lambda c:g(c,t),C)))
    t+=60
time.sleep(60); rows=[]
for c in C:
    x=[(float(q['create_time_ms']),abs(float(q['size']))) for q in j(f'delivery/usdt/trades?contract={c}&limit=1000')]
    for t in range(t0,t0+60*N,60):
        y=[(m-t,s) for m,s in x if t<=m<t+60]
        if y: rows.append((c,t,max(y)[0],sum(s for _,s in y),[R[t,o][c] for o in OFF],g(c,t)))
print('minutes from',t0,'count',N,'contracts',len(C),'candles with trades',len(rows),'clock skew %.2f s'%skew)
for lo,hi in ((0,57),(57,58),(58,59),(59,60)):
    z=[r for r in rows if lo<=r[2]<hi]
    print(f'last trade at {lo}-{hi} s: {len(z)} candles; volume differs from trades at',{f'+{o}s':sum(r[4][i]!=r[3] for r in z) for i,o in enumerate(OFF)},'at the end',sum(r[5]!=r[3] for r in z))
print('candles short at any poll: contract, open, last trade s, trades volume, polled volumes, final'); [print(r) for r in rows if any(v!=r[3] for v in r[4])]
