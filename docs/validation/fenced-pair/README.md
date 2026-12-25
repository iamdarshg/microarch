# Resource-fenced two-way native validation

This is a bounded operational improvement, not a PCB acceptance waiver. Independent baseline and candidate computations share one existing Windows mutex; no other owner may overlap this pair. It runs two subprocess workflows only when physical available memory is at least 4096 MiB and commit headroom at least 3072 MiB; otherwise one workflow, or stop if physical below 2048 MiB or commit headroom below 1024 MiB. Emergency/110-second timeout stops only owned child processes. The source and project/rules hashes must remain unchanged. The ordinary strict uncapped connectivity and full non-open marker gate is unchanged; semantic comparison is separate. The independent cap gate applies only when its actual native all-object proof passes, never as a blanket waiver.

## Reproduced evidence

- Original two-way test: native wall 25.437 s, combined sampled RSS 437.48 MiB. Both exact PCB/project/rule hashes, uncapped counts 653/649, and all 545 non-open markers matched. The deliberately stricter test failed because capped unconnected report item identities varied; retain the failed receipt.
- Exact sequential control 44.922 s, peak 222.14 MiB. Capped unconnected report identities also changed from the original despite byte-identical PCB/project/rules, same uncapped counts and all 545 non-open findings. This identifies nondeterministic capped serialization, not a new physical defect. The two-way test was 43.4% shorter on this tested workload, not a sustained fleet performance claim.
- Actual production pair accepted at 297c45413ddff7392dce58aaf5eed1c6c5d76cb7: 637→633 actual uncapped, 544 exact other marker multiset, non-fill semantic equality. Pair 24.906 s; peak 435.68 MiB; minimum physical 6047.1 MiB and commit headroom 4440.5 MiB.
- Second actual production pair accepted at 9fd964c0bb6bd48ca382dafe9d278d9d5eec08f1: 633→629, 544 exact other marker multiset, non-fill semantic equality. Pair 24.594 s; peak 433.15 MiB; minimum physical 6034.8 MiB and commit headroom 4419.6 MiB.

All raw receipts alongside this document are preserved. No credit is assigned for the speed test itself. No fabrication acceptance follows.

## Use

Windows, KiCad 9.0.7 bundled Python, ordinary Python with psutil. Prepare a fresh isolated stage with a candidate PCB produced from the exact canonical revision. Run the provided PowerShell wrapper with -Root -Stage -ExpectedHead -ExpectedRawSha -PreviousReport -PreviousOpens. It confirms canonical source, copies matching companions, acquires the shared named mutex, invokes the resource-fenced helper, and applies the same strict report gate and normalized semantic comparison. If the report gate rejects, preserve the output. Do not relaunch or suppress a failure without new evidence; apply any narrow independently justified cap classifier separately. Confirm the remote head before an authorized merge. Do not call the helper outside an acquired mutex.
 
## Semantic gate hardening and exact via-layer serialization proof

The original semantic comparison printed differences but did not itself return a failed exit. The separately versioned semantic-strict.py and validate-equivalent-refill-parallel-strict.ps1 now return nonzero on any non-fill semantic mismatch. Actual clean paired output passed; actual via-order-only serialization mismatch was correctly rejected by the default strict gate.

For the validated revision 4a28cd0a04285c807e56a2544da285e4f296eca6 the comparison found exactly four via records differing only by reversal of the two serialized layer names. All other non-fill objects matched. The separate verify-via-order-normalization.py checks exactly that condition by UUID, all other record fields and all other groups; verify-native-via-order.py independently loaded both files and proved all 512 via native properties (position, ordered physical layers, width, drill, type and net code) identical. This native receipt was reproduced byte-for-byte. An isolated negative test changed exactly one via diameter in the copied fill; the narrow verifier rejected specifically "not only endpoint order" and produced no acceptance receipt. See the three receipts alongside this document.

Only the narrow proven serialization artifact may be separately qualified. A strict mismatch must be held until both the exact order-only and native equality proofs pass. No text-normalization waiver applies to actual geometry, different layer endpoints, size, drill, net or other fields. No fabricated design or release credit.
