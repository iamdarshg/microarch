# Strict integration helper (26 Dec 2026)

Do not invoke this helper before an exact authorized isolated candidate has passed `validate-equivalent-refill-monotonic.ps1`. This is a deterministic strict-only integration gate, not a full board qualification. Cap-marker exceptions and serialization normalization still require their separate independently reviewed route; they are not silently accepted here. `-EvidenceOnly` performs prechecks without a commit or push.

## Actual runtime evidence

- Positive historical evidence-only control: prior 568, candidate 566, native all-object and semantic checks passed. Output `EVIDENCE_PRECHECK_PASS_NOT_A_MERGE`.
- Negative runtime checks: incorrect candidate SHA and no count reduction rejected as `strict receipt mismatch`; incorrect baseline SHA, injected regression and injected new dangling identifier rejected as `all-object receipt mismatch`. No canonical file touched. The synthetic mutations were in isolated receipt copies, never the canonical evidence.
- First production execution: exact remote main `60763f81dd2eaa3c27ec2d93ecc457c8e60da550` → `16fa4a813699b9164387e594105a757825d610ac`, 566 → 564 uncapped opens, other 542 markers unchanged; native 1,911 prior objects monotonic, 12 new fully connected, exact seven intended paths verified. Normal push and independent remote readback returned exit 0. Exact board blob `7827a0414bfc349c819cbfe9a74272f30dd483bc`; candidate SHA-256 `f68d136c5bd892218538279ecaa16644becddf3bccb45e9d2caf7c14d6a811de`; report SHA `40ffdcf2305ac4526b8cdff6640755a642fec836d5899e17312db78c19025930`; monotonic receipt SHA `5c9d93c7d179caa442cc6fa2948edd58f2192215d4fe672ca4e4658d2e2675d8`; exact intended paths SHA `b230d9db1a40b3de50f4025b501090fa5a8681f12a69a7f4af7a9445d2d469a7`.

No design credit is claimed for the helper or tests, and raw cumulative audit remains FAIL on its separate seven exact previously classified outer ends. No electrical/thermal/fabrication qualification inferred.
