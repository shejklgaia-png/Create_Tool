import argparse, json, math, os, time, threading, functools, subprocess
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
from PIL import Image
p=argparse.ArgumentParser();p.add_argument("--docs",type=Path,required=True);p.add_argument("--evidence",type=Path,required=True);a=p.parse_args()
a.evidence.mkdir(parents=True,exist_ok=True)
server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(SimpleHTTPRequestHandler,directory=str(a.docs)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/previews/motion/sera-white-run/r176-native-r2/"
report={"cases":[],"errors":[]}
def wait_clock(page,t):
    page.wait_for_function("(t)=>window.seraNativeLastState?.time>=t",arg=t,timeout=120000)
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=True,args=["--no-sandbox","--enable-webgl","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
    page=browser.new_page(viewport={"width":440,"height":850},device_scale_factor=1,is_mobile=True,has_touch=True,record_video_dir=str(a.evidence/"video"),record_video_size={"width":440,"height":850})
    page.on("pageerror",lambda e:report["errors"].append(str(e)))
    page.on("console",lambda msg:report["errors"].append(msg.text) if msg.type=="error" else None)
    page.goto(url,wait_until="domcontentloaded",timeout=60000)
    try:
        page.wait_for_function("window.seraNativeReady===true",timeout=90000)
    except Exception:
        page.screenshot(path=str(a.evidence/"boot-failure.png"))
        report["status"]=page.locator("#status").inner_text()
        (a.evidence/"report.json").write_text(json.dumps(report,indent=2))
        raise
    page.locator("#viewport").screenshot(path=str(a.evidence/"00-ready.png"))
    cases=[("start_stop",0,4.6),("start_stop",252,4.6),("turn90",0,3.5),("turn180",0,3.5),("idle90",0,2.8),("idle180",0,3.5),("moving_target",0,3.5),("sweep",0,9.4)]
    for i,(seq,angle,end) in enumerate(cases):
        page.evaluate("(a)=>{document.getElementById('angle').value=a;window.seraViewerSend('angle',{angle:a})}",angle)
        page.evaluate("(s)=>window.seraTest(s)",seq)
        page.evaluate("()=>window.seraViewerSend('view',{yaw:135,pitch:12})")
        page.evaluate("()=>window.seraViewerSend('zoom',{value:4.5})")
        page.evaluate("()=>window.seraViewerSend('rate',{value:1})")
        times=[.42,.58,.78,1.0,1.38,1.55,1.82,2.05,2.4,2.75,3.15,3.65,4.25] if seq=="start_stop" else ([.45,.58,.78,1.0,1.35,1.65,2.0,2.5,3.1] if seq.startswith("idle") else [.44,.65,1.0,1.32,1.48,1.68,1.95,2.4,2.85,3.3])
        if seq=="sweep": times=[.6,1.1,2.2,3.3,4.4,5.5,6.6,7.7,8.5,9.1]
        files=[]
        for t in times:
            if t>=end: continue
            wait_clock(page,t)
            f=a.evidence/f"{i+1:02d}-{seq}-{angle}-{t:.2f}.png"
            page.locator("#viewport").screenshot(path=str(f),timeout=30000)
            files.append(f.name)
        wait_clock(page,end)
        page.evaluate("()=>window.seraViewerSend('pause',{value:true})")
        trace=page.evaluate("()=>window.seraGetTrace()")
        (a.evidence/f"{i+1:02d}-{seq}-{angle}.json").write_text(json.dumps(trace))
        stages=sorted(set(x["transition"] for x in trace))
        turns=sorted(set(x["turn_stage"] for x in trace))
        speeds=[x["speed"] for x in trace]
        row={"sequence":seq,"angle":angle,"frames":len(trace),"transition":stages,"turn":turns,"max_speed":max(speeds),"end_speed":speeds[-1],"files":files}
        row["finite"]=len(trace)>20 and all(math.isfinite(v) for x in trace for v in [x["speed"],x["sole_l"],x["sole_r"],x["waist_y"]])
        if seq in ("start_stop","turn90","turn180","moving_target","sweep"):
            row["pass"]=row["finite"] and 1 in stages and 2 in stages and max(speeds)>3.9 and speeds[-1]<0.06
        if seq.startswith("idle"):
            row["pass"]=row["finite"] and 1 in turns and 2 in turns and max(speeds)<0.06
        report["cases"].append(row)
        (a.evidence/"report.json").write_text(json.dumps(report,indent=2))
    # Exercise physical pointer controls in the actual mobile browser, not just bridge commands.
    page.locator("#arena").click()
    page.locator("#enemy").select_option("stop")
    box=page.locator("#viewport").bounding_box()
    x,y=box["x"]+box["width"]*.76,box["y"]+box["height"]*.74
    page.mouse.move(x,y);page.mouse.down();page.mouse.move(x,y-65,steps=6)
    page.wait_for_function("window.seraNativeLastState?.speed>3.5",timeout=15000)
    page.locator("#viewport").screenshot(path=str(a.evidence/"09-pointer-running.png"))
    page.mouse.up()
    page.wait_for_function("window.seraNativeLastState?.transition===2",timeout=15000)
    page.locator("#viewport").screenshot(path=str(a.evidence/"10-pointer-braking.png"))
    page.wait_for_function("window.seraNativeLastState?.speed<.05 && window.seraNativeLastState?.transition===0",timeout=15000)
    page.locator("#viewport").screenshot(path=str(a.evidence/"11-pointer-idle.png"))
    report["pointer"]=True
    (a.evidence/"report.json").write_text(json.dumps(report,indent=2))
    page.close()
    browser.close()
server.shutdown()
print(json.dumps(report,ensure_ascii=False))
assert all(row.get("pass",False) for row in report["cases"]), report
