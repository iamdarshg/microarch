# PCBWay HDI release-gate ledger

**Audit date:** 2026-12-24 (IST). **Overall release gate: FAIL.**

This is a read-only review of the existing civilian MicroArch development board, not a routing change, fabrication order, or signoff. The reference process is PCBWay HDI/laser blind and buried via manufacturing, not ordinary mechanical drilling. A FAIL caused by missing process approval or mismatched evidence is not a declaration that the board is impossible to fabricate.

## Pinned audit inputs

Canonical source commit: `b1956bde6f043a8634b16fcdc1635afbbd8cd95c` (2026-12-14). The complete PCB was retrieved and its Git blob SHA-1 independently recomputed over all 3,136,016 UTF-8 bytes with the Git blob header. It matched the repository object. The project, rules, documentation and fabrication files below were fetched against the same commit and their returned blob identifiers matched the tree.

| Input path | Git blob SHA-1 |
|---|---|
| `kicad/small-board/small-board.kicad_pcb` | `344959864b7e7be3e9c33c79098f6d17c87bff26` |
| `kicad/small-board/small-board.kicad_pro` | `a447e8e6f39b6334d53c834bc565ec8c38010fb2` |
| `kicad/small-board/small-board.kicad_dru` | `394502e625430fb0cf562f404c5d8bfbf7001a7c` |
| `docs/fab-notes.md` | `02be20245fe3388b7c33589646c851a4c8a2a99f` |
| `docs/stackup-and-impedance.md` | `09a05ff1b2e2b0eb75c92cac9e52f537c1cb53bf` |
| `fab/gerbers/small-board-job.gbrjob` | `d367fa7f9df006ef0300d391619c6cbb2aead946` |
| `fab/small-board-front-in1.drl` | `f80cd35c558958d5a437be2f804c5b620b25fbb9` |
| `fab/small-board-front-in6.drl` | `a8da90a04eed302ec1c9674f86182daa6a363622` |
| `fab/small-board-in4-in4.drl` | `0a8520847decb24a123729aff8e8849d92592f79` |

A separately reported local 375-open candidate carries SHA-256 `A3EB7BF199BE71C9CCC2AB2BF3267C8A3023F0BDBB89986BDC29E267B7302D81`. Its bytes were not available to this audit; its geometry, rules, and release gate must not be inferred from the canonical source. Every next review owner must report exact board, project/rules and fabrication package hashes before applying this ledger. Missing evidence = FAIL, not a third state.

## Manufacturer authority and limitations

Official PCBWay references accessed on the audit date:

- [HDI capabilities](https://www.pcbway.com/hdi-pcb.html): broad HDI capability includes blind/buried vias and multilayer build-ups; HDI trace/space capability advertises 0.065/0.065 mm, 18–70 µm finished copper. Mechanical minimum is 0.15 mm. Standard laser range is nominally 4–8 mil; the 3 mil option is subject to evaluation and material restrictions. The table associates the 8 mil laser upper end with dielectric thickness no greater than 0.15 mm. Published case studies include nominal 0.10 mm laser holes. These examples are capability precedents, not an approval of this exact combination of materials, spans and geometry.
- [Advanced capabilities](https://www.pcbway.com/advanced-pcb-capabilities.html): via plugging capability differentiates 0.10 mm laser blind/buried features from 0.15 mm CNC features. The generic annular minimum is 3 mil; no blanket permission for 0.05 mm rings on all via technologies follows. Fill/planarization/capping descriptions must be tied to the actual laser or mechanical feature. The HDI page gives 0.254–6.5 mm for resin-filled diameters, distinct from laser plugging capability, so resin-fill terminology in the current dossier requires process clarification rather than treating every published fill process as interchangeable.

Do **not** apply CNC drill minimums to nominal 0.10 mm laser microvias. Nor use the broad HDI trace/spacing headline to assume all layer/copper combinations are accepted. There is no chosen PCBWay engineering approval for the exact stack and geometry in this audit.

## Exact source inventory

Full canonical PCB contains 467 via objects. Counts are parsed from serialized KiCad objects (not from a DRC screenshot). Counts of the four adjacent-layer microvia groups are 376 total; 37 objects are explicitly marked blind.

| Via object type | Layer span | Pad / hole (mm) | Count |
|---|---|---:|---:|
| Through | F–B | 0.45 / 0.20 | 54 |
| Micro | F–In1 | 0.20 / 0.10 | 224 |
| Micro | In1–In2 | 0.20 / 0.10 | 22 |
| Micro | In5–In6 | 0.20 / 0.10 | 54 |
| Micro | In6–B | 0.20 / 0.10 | 76 |
| Blind | F–In6 | 0.20 / 0.10 | 11 |
| Blind | In4–In6 | 0.20 / 0.10 | 11 |
| Blind | F–In3 | 0.20 / 0.10 | 6 |
| Blind | In3–In4 | 0.20 / 0.10 | 6 |
| Blind | F–In4 | 0.20 / 0.10 | 3 |

Inventory includes 1,070 serialized segments/arcs; 258 use 0.09 mm width (182 F, 65 B, 11 In1). This is a measured source fact, not a blanket physical manufacturability verdict. The 35 µm copper claim in the documentation and committed job needs the exact HDI process's corresponding conductor rules; the headline HDI minimum is not proof of that combination.

## Retained gate dispositions

| ID | Gate | Result | Evidence and disposition |
|---|---|---|---|
| HDI-01 | Exact canonical PCB provenance | PASS | Independently recomputed blob SHA matches. Does not transfer to local candidates. |
| HDI-02 | Correctly distinguish laser vs mechanical drilling | PASS | Via source classification and official process distinction above. Nominal 0.10 mm laser cases are not rejected using CNC thresholds. This PASS is limited to classification; it is not manufacturing approval. |
| HDI-03 | Exact stackup and finish consistency | FAIL | Canonical PCB has a 1.6 mm nominal thickness and eight copper layers but no serialized stackup. Stackup document claims 35 µm on all layers with gaps 0.10/0.20/0.20/0.32/0.20/0.20/0.10 mm; the committed Dec 1 job records all gaps as 0.1857 mm. That job gives finish None and 42.1×42.1 mm, whereas fab notes give ENIG and 42.0×42.0 mm. These are verified document/package contradictions, not proof of actual built-board dimensions or materials. |
| HDI-04 | Exact build-up and via-span approval | FAIL | Fab notes specify 1+N+1; stackup notes also specify internal laser spans. There are 76 inner adjacent microvias crossing documented 0.20 mm dielectric gaps and 37 blind objects, including non-adjacent span groups and six crossing the documented 0.32 mm centre. Published standard laser capability does not establish approval for those exact spans and thicknesses. The stale job's 0.1857 mm outer gap also conflicts with the standard published laser-depth envelope. Actual process approval is missing; do not equate this with a universal prohibition of arbitrary HDI builds. |
| HDI-05 | Hole, land, fill and capping applicability | FAIL | 0.10 mm laser holes have PCBWay precedent; 0.20 mm pad implies a 0.05 mm nominal annular ring. That does not establish process acceptance of the exact geometry, fill/cap method or plated land. Existing notes demand resin fill plus cap but the official published categories differ. Manufacturer-specific treatment and selected finish are missing. |
| HDI-06 | Rules reflect selected process and real geometry | FAIL | Canonical rules allow 0.075 mm global clearance, 0.09 mm track minimum, 0.10 mm through-hole minimum, 0.09 mm hole spacing and 0.25 mm edge clearance. Three named microvia rules for diameter, hole and annular width apply to **all** `A.Type == 'Via'` objects, including mechanical vias, rather than just their stated laser scope. This verifies inadequate rule discrimination; it does not assert every actual mechanical via violates PCBWay. Rule profile also permits relaxed geometry outside the documented fine-pitch field. Exact physical disposition requires process-specific criteria and evidence. |
| HDI-07 | Drill outputs and package provenance | FAIL | Committed Gerber job and drill examples are dated Dec 1, before audited main. `small-board-in4-in4.drl` advertises a same-start/end layer 5,5 buried drill and lists three 0.10 mm holes; it is internally anomalous and not reconciled with the audited board. `small-board-front-in6.drl` advertises 1→7 blind spans with eleven 0.10 mm holes. No current, exact-source fabrication package with reconciled drill spans and process plan was established. |
| HDI-08 | Final connectivity, ERC, DRC, physical warning disposition | FAIL | No native re-run was performed in this documentary audit; no exact current DRC/ERC/assembly evidence bundle was established. Historical reports or other candidates do not establish PASS. Opens, shorts, actual dimensional faults and electrical incompatibilities remain release blockers until independently verified for the exact artifact. |
| HDI-09 | Local latest candidate identity | FAIL | SHA-256 reported above, bytes not independently retrieved. No claim of equivalence with audited main. |
| HDI-10 | Assembly/manufacturability release | FAIL | Exact selected manufacturing and assembly acceptance and current output hashes are absent. Do not send to fabrication or mark ready. |

## Warning disposition policy

Retain the evidence and scope of each decision. Re-use a prior disposition only if the physical item, rule, selected manufacturer process and artifact identity still match. Teardrops are not blanket mandatory; absence is not a blocker unless the selected process or the specific reliability requirement makes them necessary. Cosmetic observations and documentation-only annotations are distinct from actual clearance, solder mask, land/drill, routing, disconnected copper, thermal, courtyard/body, or assembly problems. Native warning-level settings (including hole-to-hole and coincident holes) are not evidence of harmlessness: genuine stacked vias and their manufacturing treatment need a process-supported disposition. The explicit courtyard exemption in the current rule file and any silkscreen treatment similarly require applicable evidence, not a general waiver. No warnings were individually cleared by this audit, and no DRC suppressions were introduced.

A future owner should record the exact artifact and selected PCBWay process, the evidence for each gate, and the PASS/FAIL disposition. A new design or package hash must be independently checked where it invalidates evidence; unchanged documentation-only findings need not be rediscovered.
