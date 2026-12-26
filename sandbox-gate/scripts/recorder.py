# independent record of Gate's public spot trades and 100ms book, no Bytex code
import asyncio,json,time,sys,gzip,websockets
out,secs=sys.argv[1],float(sys.argv[2]); end=time.time()+secs
async def main():
    with gzip.open(out,"at") as f:
        while time.time()<end:
            try:
                async with websockets.connect("wss://api.gateio.ws/ws/v4/",max_size=None) as ws:
                    for ch,p in (("spot.trades",["BTC_USDT"]),("spot.order_book",["BTC_USDT","20","100ms"])):
                        await ws.send(json.dumps({"time":int(time.time()),"channel":ch,"event":"subscribe","payload":p}))
                    while time.time()<end:
                        m=await asyncio.wait_for(ws.recv(),30)
                        f.write(json.dumps({"rx":time.time_ns()})[:-1]+', "m": '+m+"}\n")
            except Exception as e:
                f.write(json.dumps({"rx":time.time_ns(),"error":repr(e)})+"\n"); await asyncio.sleep(1)
asyncio.run(main())
