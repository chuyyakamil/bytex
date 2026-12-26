import json,sys
from collections import defaultdict
rows=defaultdict(list); trades=defaultdict(dict); newest={}; later=0; msgs=0; n=0; multi=0; first=None;end=None; subs=set()
for l in open(sys.argv[1]):
    n+=1
    at,_,body=l.partition(' ')
    try: j=json.loads(body)
    except ValueError: continue
    first=first or at; end=at
    if j.get('event')=='subscribe' and j['channel']=='futures.trades': tsub=at
    if j.get('event')!='update': continue
    if j['channel']=='futures.trades':
        for t in j['result']: trades[t['contract']][t['id']]=(t['create_time_ms'],abs(t['size']),t['price'])
    elif j['channel']=='futures.candlesticks':
        msgs+=1
        for r in j['result']:
            k=r['n'][3:]
            if r['t']<newest.get(k,0): later+=1; print('row for a closed interval:',at,r)
            newest[k]=max(newest.get(k,0),r['t'])
            rows[k,r['t']].append((at,j['time_ms'],r['v'],r['c'],len(j['result'])))
print('capture',first,'to',end,'lines',n,'candle messages',msgs)
print('rows for an interval received after a newer interval had been seen:',later)
startms=(int(sys.argv[2]))
tot=bad=less=0; lags=[]; out=[]
for (k,t),x in sorted(rows.items()):
    if t<startms or t>=newest[k]: continue
    tot+=1; tr=[v for v in trades[k].values() if t*1000<=v[0]<(t+60)*1000]; s=sum(v[1] for v in tr); a=x[-1]
    if s!=a[2]:
        bad+=1; less+=a[2]<s
        out.append(f'{k} t={t} last row v={a[2]} c={a[3]} frame time_ms={a[1]} ({(a[1]-(t+60)*1000)/1000:+.1f}s from close) trades sum={s} last trade {max(tr)[2] if tr else None} at +{(max(tr)[0]-t*1000)/1000 if tr else 0:.1f}s')
print('closed 1m candles',tot,'last streamed volume differs from trades',bad,'of which lower',less); print('\n'.join(out))
