import argparse, json, math, threading, functools
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw
p=argparse.ArgumentParser()
p.add_argument("--docs",type=Path,required=True);p.add_argument("--evidence",type=Path,required=True);p.add_argument("--case",required=True)
a=p.parse_args();a.evidence.mkdir(parents=True,exist_ok=True)
cases={
"start0":("start_stop",0,[.42,.57,.68,.78,1.00,1.50,1.82,1.97,2.15,2.40,2.83,3.12,3.80,4.30]),
"start252":("start_stop",252,[.42,.57,.68,.78,1.00,1.50,1.82,1.97,2.15,2.40,2.83,3.12,3.80,4.30]),
"turn90":("turn90",0,[.42,.65,1.00,1.40,1.50,1.63,1.80,2.05,2.60,2.80,3.30]),
"turn180":("turn180",0,[.42,.65,1.00,1.40,1.50,1.63,1.80,2.05,2.60,2.80,3.30]),
"idle90":("idle90",0,[.42,.56,.65,.77,.90,1.02,1.15,1.35,1.65]),
"idle180":("idle180",0,[.42,.56,.65,.77,.90,1.02,1.15,1.35,1.50,1.75,2.05]),
"moving_target":("moving_target",0,[.42,.65,1.10,1.30,1.43,1.55,1.72,1.95,2.45,2.85,3.40]),
"sweep":("sweep",0,[.42,.65,1.20,2.45,3.45,4.45,5.45,6.45,7.45,8.45,8.65,9.20])}
seq,angle,times=cases[a.case]
server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(SimpleHTTPRequestHandler,directory=str(a.docs)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/previews/motion/sera-white-run/r176-native-r4/"
report={"case":a.case,"frames":[],"errors":[],"failed_requests":[]}
def sheet(paths,name):
    tiles=[]
    for path,caption in paths:
        with Image.open(path) as im:
            im=im.convert("RGB")
            im.thumbnail((270,335))
            tile=Image.new("RGB",(274,365),"#18212a")
            tile.paste(im,((274-im.width)//2,0))
            ImageDraw.Draw(tile).text((4,338),caption,fill="white")
            tiles.append(tile)
    cols=4
    result=Image.new("RGB",(cols*274,((len(tiles)+cols-1)//cols)*365),"#18212a")
    for i,im in enumerate(tiles):result.paste(im,((i%cols)*274,(i//cols)*365))
    result.save(a.evidence/name,quality=92)
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=True,args=["--no-sandbox","--enable-webgl","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
    ctx=browser.new_context(viewport={"width":440,"height":850},device_scale_factor=1,is_mobile=True,has_touch=True,record_video_dir=str(a.evidence/"video"),record_video_size={"width":440,"height":850})
    page=ctx.new_page()
    page.on("pageerror",lambda e:report["errors"].append(str(e)))
    page.on("response",lambda r:report["failed_requests"].append([r.status,r.url]) if r.status>=400 else None)
    page.goto(url,wait_until="domcontentloaded",timeout=60000)
    page.wait_for_function("window.seraNativeReady===true",timeout=90000)
    page.evaluate("""({s,a})=>{document.getElementById('angle').value=a;window.seraTest(s);window.seraViewerSend('pause',{value:true});window.seraViewerSend('view',{yaw:135,pitch:12});window.seraViewerSend('zoom',{value:3.7});window.seraViewerSend('rate',{value:1});}""",{"s":seq,"a":angle})
    images=[]
    for idx,t in enumerate(times):
        state=page.evaluate("""(t)=>{const n=Math.max(0,Math.round((t-window.seraNativeLastState.time)*60));for(let i=0;i<n;i++)window.seraViewerSend('step');return window.seraNativeLastState;}""",t)
        assert abs(state["time"]-t)<.026,(t,state["time"])
        page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        path=a.evidence/f"{idx:02d}-{t:.2f}.png"
        page.locator("#viewport").screenshot(path=str(path),timeout=30000)
        after=page.evaluate("()=>window.seraNativeLastState")
        assert abs(after["time"]-state["time"])<1e-7,(state["time"],after["time"])
        tag="START" if state["transition"]==1 else "BRAKE" if state["transition"]==2 else "TURN"+str(state["turn_stage"]) if state["turn_stage"] else "RUN" if state["speed"]>.05 else "WAIT"
        caption=f'{state["time"]:.2f}s {tag} {state["speed"]:.2f}m/s'
        images.append((path,caption));report["frames"].append({"file":path.name,"caption":caption,"state":state})
        if idx in (3,7) and a.case!="sweep":
            for yaw in (90,0,180):
                page.evaluate("(yaw)=>window.seraViewerSend('view',{yaw,pitch:8})",yaw)
                page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                alt=a.evidence/f"{idx:02d}-{t:.2f}-yaw{yaw}.png"
                page.locator("#viewport").screenshot(path=str(alt),timeout=30000)
                images.append((alt,caption+f" yaw{yaw}"))
            page.evaluate("()=>window.seraViewerSend('view',{yaw:135,pitch:12})")
    trace=page.evaluate("()=>window.seraGetTrace()")
    (a.evidence/"trace.json").write_text(json.dumps(trace))
    limits={"neck_local":[15,20,10],"head_local":[25,45,12],"head_chest":[30,60,15]}
    assert len(trace)>10
    observations=trace+[f["state"] for f in report["frames"]]
    maxima={k:[max(abs(float(x[k][i])) for x in observations) for i in range(3)] for k in limits}
    report["local_limits_deg"]=limits
    report["local_max_deg"]=maxima
    report["samples_checked"]=len(observations)
    for k,limit in limits.items():
        assert all(math.isfinite(v) and v<=limit[i]+.03 for i,v in enumerate(maxima[k])),(a.case,k,maxima[k],limit)
    sheet(images,"contact.jpg")
    for speed in (1,.5):
        page.evaluate("""({s,a,rate})=>{document.getElementById('angle').value=a;window.seraTest(s);window.seraViewerSend('view',{yaw:90,pitch:10});window.seraViewerSend('zoom',{value:4});window.seraViewerSend('rate',{value:rate});}""",{"s":seq,"a":angle,"rate":speed})
        page.wait_for_function("(t)=>window.seraNativeLastState?.time>=t",arg=times[-1]+.2,timeout=90000)
        page.evaluate("()=>window.seraViewerSend('pause',{value:true})")
        report.setdefault("continuous",[]).append({"speed":speed,"end":page.evaluate("()=>window.seraNativeLastState.time")})
    assert not report["errors"],report["errors"]
    assert all(u.endswith("/favicon.ico") for _,u in report["failed_requests"]),report["failed_requests"]
    assert all(math.isfinite(f["state"]["speed"]) for f in report["frames"])
    report["pass"]=True
    (a.evidence/"report.json").write_text(json.dumps(report,indent=2))
    ctx.close();browser.close()
server.shutdown()
print(json.dumps({"case":a.case,"frames":len(report["frames"]),"continuous":report["continuous"],"local_max_deg":report["local_max_deg"],"samples_checked":report["samples_checked"],"pass":True}))
