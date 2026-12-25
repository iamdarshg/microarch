import collections, json, sys, hashlib
from pathlib import Path
p=Path(sys.argv[1]); prior=Path(sys.argv[2]); prior_n=int(sys.argv[3])
B=json.loads((p/"filled-base.json").read_text(encoding="utf-8-sig")); C=json.loads((p/"filled-candidate.json").read_text(encoding="utf-8-sig")); R=json.loads(prior.read_text(encoding="utf-8-sig")); N=json.loads((p/"counts.json").read_text(encoding="utf-8-sig"))
k=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"))
b=collections.Counter(map(k,B["violations"])); c=collections.Counter(map(k,C["violations"])); r=collections.Counter(map(k,R["violations"]))
receipt={"priorCanonicalOpens":prior_n,"refilledBaseOpens":N["base"],"newOpens":N["candidate"],"newVsRefill":sum((c-b).values()),"newVsPriorCanonical":sum((c-r).values()),"goneVsPriorCanonical":sum((r-c).values()),"priorFindings":len(R["violations"]),"candidateFindings":len(C["violations"]),"candidateSha":hashlib.sha256((p/"filled-candidate.kicad_pcb").read_bytes()).hexdigest(),"candidateReportSha":hashlib.sha256((p/"filled-candidate.json").read_bytes()).hexdigest()}
receipt["strictGate"]=N["candidate"]<prior_n and N["candidate"]<N["base"] and receipt["newVsRefill"]==0 and receipt["newVsPriorCanonical"]==0
(p/"validation-receipt.json").write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt))
sys.exit(0 if receipt["strictGate"] else 1)
