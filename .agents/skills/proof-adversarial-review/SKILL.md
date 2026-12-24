---
name: proof-adversarial-review
description: Independently attack the scientific meaning of Uni-Dock-Rattle proofs and check mutation evidence against the current proof sources. Use before accepting a proof or increasing verification claims.
license: Apache-2.0
---
<!-- Copyright 2026 Hang Zheng. SPDX-License-Identifier: Apache-2.0 -->
# Challenge the claim before reading the solution

From the engine checkout, reconstruct the intended property independently. Exhibit an in-domain witness and a nontrivial violating implementation. Check that the reference does not call the candidate. Inspect changed preconditions, hidden assumptions, units, omitted branches, and whether the tolerance could admit a zero or constant answer. Compare the proposed domain against observed production inputs.

Choose adversarial cases by obligation. Try a duplicate last pair, two different indices at identical coordinates, exactly 8 angstrom and its neighbors, a dropped angular factor, opposite internal updates with the same destination, and a nonzero incoming sum near half an ulp. For each give the expected outcome, actual result and smallest reproducer. Require an independent numerical oracle for scientific behavior.

Run `scripts/ci.sh proofs` in an isolated worktree on the development host. Set `FRESH_REPORT` to its `standalone.json` and run `python3 -m scripts.research audit "$FRESH_REPORT"`. For historical receipts, use the matching source revision. The audit checks project source hashes, a common AnTT build identity, positive counts, use of the reviewed native natural-number operations, and the full directed mutation multiset from `scripts/proof_audit.py`. These projects use the `nat` extension, so the report records `clean: false` and an empty list of assumptions.

Inspect the original diagnostic for every new or changed mutation. The allowlist of rejection kinds screens out name lookup, syntax and resource errors. A type mismatch or failed tactic alone cannot distinguish a false proposition from a broken proof of a true one. Show a counterexample in the original domain and check that the intended declaration failed directly. For a missing operator, repair the mutation and rerun it. Run native implementation mutations separately via `scripts/ci.sh rattle`.

Report exact revision, checked assumptions, rejected variants, surviving variants and missing implementation links. A matching receipt does not replay the checker. Request independent review when author and reviewer share the same assumptions. Preserve failed artifacts and block the affected claim until resolved.
