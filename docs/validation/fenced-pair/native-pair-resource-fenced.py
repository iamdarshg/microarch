import os,sys,time,json,hashlib,subprocess,threading,ctypes,concurrent.futures
from pathlib import Path
import psutil
D=Path(sys.argv[1]);P=Path(r"C:\Program Files\KiCad\9.0\bin\python.exe");K=P.with_name("kicad-cli.exe")
class PERF(ctypes.Structure):
 _fields_=[("cb",ctypes.c_ulong),("CommitTotal",ctypes.c_size_t),("CommitLimit",ctypes.c_size_t),("CommitPeak",ctypes.c_size_t),("PhysicalTotal",ctypes.c_size_t),("PhysicalAvailable",ctypes.c_size_t),("SystemCache",ctypes.c_size_t),("KernelTotal",ctypes.c_size_t),("KernelPaged",ctypes.c_size_t),("KernelNonpaged",ctypes.c_size_t),("PageSize",ctypes.c_size_t),("HandleCount",ctypes.c_ulong),("ProcessCount",ctypes.c_ulong),("ThreadCount",ctypes.c_ulong)]
def mem():
 p=PERF();p.cb=ctypes.sizeof(p);assert ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(p),p.cb);return {"available_mib":round(p.PhysicalAvailable*p.PageSize/2**20,1),"commit_headroom_mib":round((p.CommitLimit-p.CommitTotal)*p.PageSize/2**20,1)}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot():return {f"{n}.{e}":sha(D/f"{n}.{e}") for n in ("base","candidate") for e in ("kicad_pcb","kicad_pro","kicad_dru")}
start=time.monotonic();initial=mem();workers=2 if initial["available_mib"]>=4096 and initial["commit_headroom_mib"]>=3072 else 1
assert initial["available_mib"]>=2048 and initial["commit_headroom_mib"]>=1024,"insufficient resource headroom"
R={"status":"FAIL","worker_count":workers,"initial_memory":initial,"minimum_memory":initial.copy(),"source_before":snapshot(),"workers":{},"peak_combined_mib":0.0};active={};lock=threading.Lock();stop=threading.Event()
code='import pcbnew as p,sys,os;b=p.LoadBoard(sys.argv[1]);p.ZONE_FILLER(b).Fill(b.Zones());b.BuildConnectivity();print("COUNT="+str(b.GetConnectivity().GetUnconnectedCount(False)),flush=True);assert p.SaveBoard(sys.argv[2],b);os._exit(0)'
def invoke(n,phase,args):
 f=D/f"{n}-{phase}.log";t=time.monotonic();pk=0
 with f.open("wb") as o:
  proc=subprocess.Popen([str(a) for a in args],stdout=o,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
  with lock:active[proc.pid]=proc
  try:
   while proc.poll() is None:
    if stop.is_set() or time.monotonic()-start>110:proc.kill();proc.wait(timeout=5);raise RuntimeError("owned child stopped for timeout/resource gate")
    try:pk=max(pk,psutil.Process(proc.pid).memory_info().rss/2**20)
    except (psutil.NoSuchProcess,psutil.AccessDenied):pass
    time.sleep(.1)
   if proc.returncode!=0:raise RuntimeError(f"{n} {phase} exit={proc.returncode}")
  finally:
   with lock:active.pop(proc.pid,None)
 return {"seconds":round(time.monotonic()-t,3),"peak_mib":round(pk,2)}
def work(n):
 a=D/f"{n}.kicad_pcb";b=D/f"filled-{n}.kicad_pcb";rr=D/f"filled-{n}.json";z={}
 z["refill"]=invoke(n,"refill",[P,"-c",code,a,b])
 for e in ("kicad_pro","kicad_dru"):
  assert sha(D/f"{n}.{e}")==sha(D/f"filled-{n}.{e}"),f"{n} settings changed after fill"
 z["drc"]=invoke(n,"drc",[K,"pcb","drc","--format","json","--severity-all","-o",rr,b])
 count=[i for i in (D/f"{n}-refill.log").read_text(errors="replace").splitlines() if i.startswith("COUNT=")]
 assert len(count)==1
 z["uncapped"]=int(count[0].split("=")[1]);z["board_sha"]=sha(b);z["report_sha"]=sha(rr)
 return z
try:
 with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
  fut={n:ex.submit(work,n) for n in ("base","candidate")}
  while not all(f.done() for f in fut.values()):
   m=mem();R["minimum_memory"]={k:min(m[k],R["minimum_memory"][k]) for k in m}
   if m["available_mib"]<2048 or m["commit_headroom_mib"]<1024 or time.monotonic()-start>110:stop.set()
   rss=0
   with lock:ids=list(active)
   for pid in ids:
    try:rss+=psutil.Process(pid).memory_info().rss/2**20
    except (psutil.NoSuchProcess,psutil.AccessDenied):pass
   R["peak_combined_mib"]=max(R["peak_combined_mib"],rss);time.sleep(.1)
  for n,f in fut.items():R["workers"][n]=f.result()
 R["source_after"]=snapshot();assert R["source_before"]==R["source_after"],"source modified"
 (D/"counts.json").write_text(json.dumps({n:z["uncapped"] for n,z in R["workers"].items()}))
 R["status"]="PASS"
except Exception as e:R["error"]=repr(e)
finally:
 R["elapsed_seconds"]=round(time.monotonic()-start,3);R["ending_memory"]=mem();(D/"parallel-pair-receipt.json").write_text(json.dumps(R,indent=2));print(json.dumps({k:v for k,v in R.items() if k not in ("source_before","source_after")}),flush=True)
if R["status"]!="PASS":sys.exit(1)
