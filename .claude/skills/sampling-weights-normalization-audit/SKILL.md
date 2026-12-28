---
name: sampling-weights-normalization-audit
description: Check explicit expected group membership and nonnegative decimal sampling weights against a declared group total. Detect duplicate, missing or unknown sample weights and exact normalization discrepancies without modifying weights or inferring statistical validity.
---

# Sampling weights normalization audit

Use for weights intentionally assigned to disjoint groups and a positive total explicitly supplied for each group. Do not choose a target, normalize automatically, infer probabilities, or claim statistical representativeness.

1. Obtain the exact group IDs, expected member IDs, known assigned weights and target for each group. Read [references/contract.md](references/contract.md). This is a declared disjoint membership model, not support for cross-group reuse.
2. Run the helper on one explicitly admitted local file:
   `python3 /path/to/skill/scripts/audit.py /path/to/manifest.json`
   Resolve the helper relative to this skill directory; do not scan directories, load external artifacts, execute manifests or change source data.
3. Report group, target, known sum, remaining-to-target (target minus known sum), missing and unknown IDs, and verdict. FAIL means a contradiction is established or input is malformed; REVIEW means incomplete evidence. PASS requires complete expected weight assignments and exact equality.
4. A known sum exceeding a declared target is FAIL even if values remain unknown because all weights are nonnegative. A partial sum equal to target does not mean unknown members have zero weight.

This is an arithmetic and explicit membership audit only. It does not certify a sample design, statistical estimator, causal conclusion, clinical interpretation or distribution.
