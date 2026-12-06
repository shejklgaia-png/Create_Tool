"""Material Painter 0.1.8 local export bridge. Never edits live layers or loads documents."""
import argparse,hashlib,http.client,json
from pathlib import Path
from PIL import Image
VERSION="0.1.8"
def digest(d):return hashlib.sha256(json.dumps(d,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def rpc(port,method,params=None):
    if not 39831<=port<=39840:raise ValueError("Use the app's local MCP port")
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=120)
    try:
        conn.request("POST","/mcp",json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params or {}}),{"Content-Type":"application/json","Accept":"application/json"})
        r=conn.getresponse()
        raw=r.read(4*1024*1024+1)
        if r.status!=200 or len(raw)>4*1024*1024:raise RuntimeError("Unexpected response: "+str(r.status))
        d=json.loads(raw)
        if d.get("id")!=1 or "error" in d:raise RuntimeError("MCP error: "+str(d.get("error")))
        return d["result"]
    finally:conn.close()
def call(port,name,args=None):
    if name not in {"get_state","list_presets","export_textures"}:raise ValueError("Tool prohibited")
    r=rpc(port,"tools/call",{"name":name,"arguments":args or {}})
    if r.get("isError") or len(r["content"])!=1 or r["content"][0]["type"]!="text":raise RuntimeError("Unexpected tool response")
    return json.loads(r["content"][0]["text"])
def probe(port):
    info=rpc(port,"initialize",{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"sera-local-export","version":"1"}})
    if info["serverInfo"]!={"name":"material-painter","version":VERSION}:raise ValueError("Unreviewed server identity/version")
    tools={t["name"] for t in rpc(port,"tools/list")["tools"]}
    if not {"get_state","list_presets","export_textures"}<=tools:raise ValueError("Missing reviewed tools")
    state=call(port,"get_state")
    presets=call(port,"list_presets")
    return {"state":state,"state_sha256":digest(state),"export_presets":presets["export_presets"],"server":info["serverInfo"]}
def export(port,expected,out):
    before=probe(port)
    if before["state_sha256"]!=expected:raise RuntimeError("Live document state differs from reviewed snapshot")
    if "Godot 4 (ORM)" not in before["export_presets"]:raise RuntimeError("Required preset missing")
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    data=call(port,"export_textures",{"folder":str(out),"preset":"Godot 4 (ORM)","prefix":"sera_candidate","format":"png","bit_depth":8,"size":1024,"padding":"dilate:8"})
    files=[];names=set()
    for f in data["files"]:
        p=Path(f).resolve()
        if not p.is_relative_to(out) or not p.is_file() or p.suffix.lower()!=".png":raise RuntimeError("Unexpected output path/type")
        rel=str(p.relative_to(out))
        if rel in names:raise ValueError("Duplicate exported path")
        names.add(rel)
        raw=p.read_bytes()
        if len(raw)<33 or raw[:8]!=b"\x89PNG\r\n\x1a\n" or raw[12:16]!=b"IHDR":raise ValueError("Invalid PNG header")
        depth=raw[24]
        height=p.stem.endswith("_Height")
        # Godot preset deliberately exports Height as 16-bit even for 8-bit color/data selection.
        modes=("I;16","I;16B","I;16L","I") if height else ("RGB","RGBA","L")
        with Image.open(p) as im:
            if im.size!=(1024,1024) or im.format!="PNG" or im.mode not in modes or depth!=(16 if height else 8):
                raise ValueError(f"Unexpected image format: {rel} {im.size} {im.mode} depth={depth}")
            mode=im.mode;im.verify()
        files.append({"name":rel,"mode":mode,"bit_depth":depth,"sha256":hashlib.sha256(raw).hexdigest()})
    if not files or not all(any(Path(n).stem.endswith(s) for n in names) for s in ("_Albedo","_ORM","_Normal")):
        raise RuntimeError("Missing mandatory exported maps")
    after=probe(port)
    if before["state_sha256"]!=after["state_sha256"]:raise RuntimeError("Document changed during export; quarantine")
    report={"engine":"Material Painter","version":VERSION,"reviewed_state_sha256":expected,"files":files,"quality_approved":False,"status":"candidate_pending_visual","limits":["State snapshot is not a complete document hash; use a separate local copy and do not edit during export","UV/material identity, channel semantics and native render need separate review"]}
    (out/"receipt.json").write_text(json.dumps(report,indent=2))
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--port",type=int,default=39831)
    p.add_argument("--export",action="store_true");p.add_argument("--expected-state-sha256");p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.export and not (a.output and a.expected_state_sha256):p.error("Export requires explicit output and reviewed state hash")
    print(json.dumps(export(a.port,a.expected_state_sha256,a.output) if a.export else probe(a.port),indent=2))
