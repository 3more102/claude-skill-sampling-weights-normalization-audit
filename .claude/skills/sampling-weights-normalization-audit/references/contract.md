# Manifest contract, version 1

One UTF-8 JSON object with exactly `schema_version` (integer 1), and `groups` (nonempty array). Each group has exactly:

- `id`: unique group ID.
- `target`: positive exact decimal string, or null if unknown; no implicit 1 or other default.
- `expected_members`: nonempty ordered array of sample IDs. IDs must be unique within and **across** groups. Groups are explicitly disjoint; repeated use across groups is outside this schema.
- `weights`: array of objects with exactly `id` and `weight`. Each assignment must refer to an expected member in the same group; duplicate assignments are invalid. Weight is nonnegative exact decimal string, or null if unknown. Omitted expected IDs are distinguished from explicit nulls.

Identifiers are ASCII letters/digits first, thereafter letters/digits/dots/underscores/hyphens, length 1–64. Numeric strings have no signs (including negative zero), whitespace, separators, exponent or leading integer zeros; fractional point requires 1–12 digits. Weight absolute cap 10^12, target positive and cap 5×10^16. All computations exact integer trillionths; no tolerance, rounding or renormalization. JSON duplicate keys, numbers in place of value strings, floats, and NaN/infinities rejected. Up to 256 groups and 50,000 total expected members; weights bounded by member count. Input file at most 2 MiB, regular POSIX file, no symlink leaf/FIFO/directory. Full identity/type/size/time metadata checked before open, after open, after bounded read and against final path. Parent directories must be trusted; not a filesystem sandbox or proof against an adversarial concurrent writer. No directory scans or network.

## Verdict

- Exact complete known sum equals declared target: PASS, including individual zero weights.
- Complete sum differs: FAIL.
- Known partial sum exceeds target: FAIL because unknown weights are nonnegative.
- Known partial sum plus maximum permitted unknown weights cannot reach target: FAIL under this data contract.
- Missing or null weights, null target: REVIEW unless a contradiction is already established.
- Malformed schema, duplicate IDs, undeclared weight assignments, and invalid values: FAIL.

Global FAIL outranks REVIEW; PASS requires every group to pass. CLI exit 0 PASS, 1 REVIEW, 2 FAIL. Outputs distinguish missing and explicit null weights. Remaining-to-target may be negative and is not a prescription for modifying weights. Input error output contains no group totals. Report is an audit of supplied values only; no inferred probabilities, validity of sampling or survey estimation, confidence intervals, or statistical/clinical certification.
