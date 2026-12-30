#!/usr/bin/env python3
"""Generate exact-name, provisional differential skew warnings and report fail-closed SI review.

Usage: python3 diff_pair_review.py BOARD --rules PATH [--native-report JSON]
Without --rules the audit is read-only. Rule generation is idempotent.
Run with KiCad's Python for the track/pad inventory, e.g. /usr/bin/python3.
"""
import argparse, collections, json, pathlib, re
PAIR = re.compile(r"^(?:DDR3_(?:CLK|DQS[0-3])|(?:CSI|DSI)_(?:CLK[01]?|D[0-3])|(?:SOC_USB|USB_HOST|USB|CHG)_D|PCIE_(?:REFCLK|RX|TX))[PN]$")
BEGIN = "# BEGIN EXACT DIFFERENTIAL REVIEW (generated)"
END = "# END EXACT DIFFERENTIAL REVIEW (generated)"

def groups(text):
    result = collections.defaultdict(dict)
    for name in set(re.findall(r'\(net "([^"]+)"\)', text)):
        if PAIR.fullmatch(name.rsplit("/", 1)[-1]):
            result[name[:-1]][name[-1]] = name
    return dict(sorted(result.items()))

def profile(name):
    short = name.rsplit("/", 1)[-1]
    if short.startswith(("CSI_", "DSI_")):
        return {"interface":"MIPI D-PHY","target_ohm":100,"skew_mm":0.10,"status":"internal design-review target","nominal_width_mm":0.12,"nominal_gap_mm":0.10}
    if short.startswith(("DDR3_",)):
        return {"interface":"DDR3L","target_ohm":100,"skew_mm":0.10,"status":"provisional engineering review only; not PHY-vendor published","nominal_width_mm":0.10,"nominal_gap_mm":None}
    if short.startswith("PCIE_"):
        return {"interface":"PCIe","target_ohm":100 if short.endswith("REFCLK") else 85,"skew_mm":0.127,"status":"generic TI review target; not RK3562-specific","nominal_width_mm":None,"nominal_gap_mm":None}
    return {"interface":"USB2","target_ohm":90,"skew_mm":0.15,"status":"internal design-review target","nominal_width_mm":0.20,"nominal_gap_mm":0.10}

def generate(text, pairs):
    if (BEGIN in text) != (END in text):
        raise ValueError("incomplete generated rule delimiters")
    if BEGIN in text:
        text = text[:text.index(BEGIN)] + text[text.index(END)+len(END):]
    lines = [BEGIN, "# Warning-only design review; no physical impedance, gap or width qualification.",
             "# Exact full net identities. One rule per pair, no cross-pair length comparisons."]
    for name, pol in pairs.items():
        if set(pol) != {"P","N"}:
            continue
        spec = profile(name)
        assert not any(x in n for n in pol.values() for x in "'\"\n")
        cond = f"A.NetName == '{pol['P']}' || A.NetName == '{pol['N']}'"
        lines += [f'(rule "Review skew {name.rsplit("/",1)[-1]}"',
                  '  (severity warning)',
                  f'  (constraint skew (max {spec["skew_mm"]}mm))',
                  f'  (condition "{cond}"))', ""]
    lines += [END]
    return text.rstrip()+"\n\n"+"\n".join(lines)+"\n"

def audit(path, pairs, text, native_report):
    import pcbnew
    b = pcbnew.LoadBoard(str(path))
    tracks = collections.defaultdict(list)
    pads = collections.Counter()
    for t in b.GetTracks():
        tracks[t.GetNetname()].append(t)
    for f in b.GetFootprints():
        pads.update(p.GetNetname() for p in f.Pads())
    opens = [] if native_report is None else native_report.get('unconnected_items',[])
    result = {}
    for name, pol in pairs.items():
        spec = profile(name)
        legs = {}
        for polarity, net in sorted(pol.items()):
            ts = tracks[net]
            segs = [t for t in ts if not isinstance(t, pcbnew.PCB_VIA)]
            vias = [t for t in ts if isinstance(t, pcbnew.PCB_VIA)]
            widths = sorted({round(pcbnew.ToMM(t.GetWidth()),6) for t in segs})
            span = collections.Counter((b.GetLayerName(v.TopLayer()),b.GetLayerName(v.BottomLayer())) for v in vias)
            legs[polarity] = {"net":net,"pads":pads[net],"segments":len(segs),"vias":len(vias),
                              "copper_length_mm":round(sum(pcbnew.ToMM(t.GetLength()) for t in segs),6),
                              "layer_widths_mm": sorted({(b.GetLayerName(t.GetLayer()),round(pcbnew.ToMM(t.GetWidth()),6)) for t in segs}),
                              "observed_widths_mm":widths,"via_spans":{f"{a}->{z}":n for (a,z),n in span.items()},
                              "native_open_markers":None if native_report is None else sum(
                                  any(("["+net+"]") in i.get("description","") for i in o.get("items",[])) for o in opens)}
        delta = None
        if len(legs)==2:
            delta = round(abs(legs["P"]["copper_length_mm"]-legs["N"]["copper_length_mm"]),6)
        result[name] = dict(spec,legs=legs,copper_length_delta_mm=delta,
                            width_deviation_from_router_nominal=any(
                                any(abs(w-spec["nominal_width_mm"])>1e-6 for w in l["observed_widths_mm"])
                                for l in legs.values()) if spec["nominal_width_mm"] is not None else None,
                            imped_signoff="HOLD",matching_signoff="HOLD",
                            reason="Missing native endpoint-path and stackup/coupon verification; copper-sum length is not electrical path length.")
    stackup = bool(re.search(r"\(stackup\b",text))
    return {"board":str(path),"serialized_stackup":stackup,"impedance_signoff":"HOLD",
            "signoff_reason":"Manufacturer stackup, layer reference and coupon approval not established" if stackup else "No serialized stackup; manufacturer approval/reference/coupons unverified",
            "pair_count":len(pairs),"complete_net_name_pairs":sum(set(v)=={"P","N"} for v in pairs.values()),"pairs":result}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("board",type=pathlib.Path); ap.add_argument("--rules",type=pathlib.Path); ap.add_argument("--native-report",type=pathlib.Path)
    a=ap.parse_args(); text=a.board.read_text(); pairs=groups(text)
    if a.rules:
        a.rules.write_text(generate(a.rules.read_text(),pairs))
    native=json.loads(a.native_report.read_text()) if a.native_report else None
    print(json.dumps(audit(a.board,pairs,text,native),indent=2))
if __name__=="__main__":main()
