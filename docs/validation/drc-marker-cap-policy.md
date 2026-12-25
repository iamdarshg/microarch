# Native DRC warning-list cap: verified classification

This note records an actual reporting artifact, not a blanket ignore list or a manufacturing waiver. All reported pre-existing dangling items remain open design issues. A newly displayed UUID must not be counted as a newly introduced defect if the native full-state comparison proves that it was already dangling with the same geometry and endpoint status.

## Verified run, 26 December 2026

- Exact base commit: fc88e146dfbf4bdadbc89f1e44c2cb42374a9b87.
- Exact accepted commit: 37c9efd21a45b17a10295fde60ed2da4b09e2f1f.
- Actual uncapped native connection count: 655 → 653. Native other-finding list: 545 → 545.
- Native KiCad 9.0.7 paired refills, unchanged project and rule files. The displayed track-dangling and via-dangling categories cap at 199.
- All 1,635 existing track/via objects compared; 2 new objects both non-dangling; 3 existing deficiencies improved; no native regressions. Non-fill semantic comparison exact.
- Classification receipt SHA-256: 5675729155ED08F2C70545F623FC55E2D37DB313F972AEE70DA551C793A9A2AE.
- Board SHA-256: EFDC2DE7EC5069C17A226DEC34ACC5637C2231E2777512A29CD47B376B893F98.
- Native report SHA-256: F5E8E604CF543B2207C0C7F1D1C7351AB2DFDFBFE3B4035CD09B782AD89A49F8.

### Newly visible, but pre-existing and unchanged

| Class | Exact UUID | Disposition |
|---|---|---|
| track_dangling | 262a5211-58d7-4203-ac33-3e6c92e84ddf | Pre-existing, still open |
| via_dangling | 3e24bf9e-a6d7-4838-8cee-8ddfce9d94e1 | Pre-existing, still open |
| via_dangling | 00e0ea49-3557-45f7-816b-33a74f55469b | Pre-existing, still open |

### Native state genuinely improved

| Class | Exact UUID |
|---|---|
| via_dangling | 414ad090-faf9-483e-8704-37a23f022ee6 |
| via_dangling | 8af90d8b-106b-4b9c-ab1c-30106fad3b14 |
| track_dangling | ce89090f-a621-45e9-822c-c1018a0fa8c0 |

## Acceptance gate

1. Preserve the strict native marker-multiset result, exact canonical hash, paired refilled baseline/candidate, report and settings hashes, and native uncapped connection counts.
2. Prefer the strict gate. If it rejects solely due to capped warning visibility, use the independent native comparator in docs/validation/verify-native-capped-dangling.py. It must prove unchanged geometry and native states for each newly displayed marker, no regressions across all existing track/via objects, no added dangling objects, a reduction of actual uncapped connections, and no other new markers.
3. Independently compare raw additive candidate against the filled candidate excluding only generated fill; any unrelated changes block integration.
4. The native comparator's negative regression test used a copy of the actual candidate report with a synthetic clearance error. It returned exit 1 ("new marker not capped dangling") and produced no acceptance receipt. The genuine native paired case returned exit 0 with explicit capGate=true.
5. Do not ignore or suppress an actual new error. A later combined attempt reducing 653 → 649 introduced a tracks_crossing error and was rejected despite the reduction. Never count it as accepted.
6. Do not mark this board fabrication-ready on these connectivity results; full remaining DRC/ERC, electrical and manufacturing acceptance are separate.

Use the comparator with the KiCad-bundled Python that provides pcbnew, an isolated stage directory containing filled-base.kicad_pcb/.json, filled-candidate.kicad_pcb/.json and counts.json, the exact prior canonical report, and the prior uncapped count. Read cap-validation-receipt.json plus cap-native-states.json, and preserve failed attempts. A successful syntax check alone is insufficient.

 
## Second independently accepted run

- Base 37c9efd21a45b17a10295fde60ed2da4b09e2f1f; accepted 327d3fdca0743b12a248306dbadbfbdcaf456a82.
- Native 653 → 649, 545 serialized other findings both sides. All 1,637 existing track/via objects checked, 8 new objects non-dangling, two prior native statuses improved, zero regressions. Only two warning-count-cap exposures, not new actual defects. Non-fill semantic identity verified.
- Board SHA-256 6216FF25D4B5F717D8F0B1B8813D929E99B608A62C7AEF6B1F9310D65C17A664.
- Report SHA-256 C696D90B0BEF96A2FD45164553C648E49CADBD5C3E0A7EA8F08B1AB0D27C7FFE.
- Exact receipts: [first](cap-receipt-37c9efd.json), [second](cap-receipt-327d3fd.json). Newly surfaced UUIDs remain existing unresolved findings; no blanket DRC exclusion.
 
## V2 narrow extension: actual isolated-copper warning removal

The original comparator is unchanged. A separately versioned [V2](verify-native-capped-dangling-v2.py) accepts a disappearing isolated_copper warning only when its category genuinely decreases and no new non-dangling warning/error is introduced; the existing native all-object monotonic proof and exact baseline marker equivalence remain mandatory.

Actual tested base 4f5bef194d1098f515f4e4c026b88a7633c4f739, accepted board commit 0c31f7f37a5e430224e374553ada40be027d3337: 647 → 642 uncapped, 545 → 544 other findings. One capped track warning proved already present and one isolated-copper warning genuinely disappeared. All 1,647 existing states verified, 15 new objects non-dangling; no regression, non-fill semantic identity exact. [Receipt](cap-receipt-0c31f7f.json) SHA-256 EC440409F55EA18F500BB9A996BDD93AD3CE8B44A76D9909A2274827951056CD.

Regression test of V2 on isolated copied actual reports with an injected synthetic clearance error: exit 1, explicit rejection, no acceptance receipt. V2 actual valid case exit 0. This is a narrow verified change, not a generic suppression of new warnings/errors.
