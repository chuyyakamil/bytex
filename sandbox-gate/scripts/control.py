# usage: control.py <node name> <out.jsonl> [strategy.json]; records every control message, asks for a view each minute
import socket,sys,time,json,os,threading
name,out=sys.argv[1:3]; path=f"/tmp/bytex-{name}.sock"
while True:
    try:
        s=socket.socket(socket.AF_UNIX); s.connect(path); break
    except OSError: s.close(); time.sleep(.2)
send=lambda t,p=None: s.sendall((json.dumps({"type":t,"payload":p,"ts":time.time_ns()})+"\n").encode())
if len(sys.argv)>3:
    time.sleep(8)  # the instrument has to be in the node's cache first
    send("add-strategy",{"path":os.path.abspath(sys.argv[3])}); time.sleep(2); send("start-strategy",{"id":"BarObserver-001"})
def poll():
    while True:
        try: send("view")
        except OSError: return
        time.sleep(60)
threading.Thread(target=poll,daemon=True).start()
with open(out,"w") as f:
    for line in s.makefile():
        f.write(json.dumps({"rx":time.time_ns()})[:-1]+', "m": '+line.strip()+"}\n"); f.flush()
