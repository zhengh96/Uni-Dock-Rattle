---
name: scientific-research-design
description: Design a falsifiable Uni-Dock-Rattle experiment before viewing outcomes. Use for protocol changes, holdout selection, ablations and statistical decisions. The automated plan check targets paired redocking only.
license: Apache-2.0
---
<!-- Copyright 2026 Hang Zheng. SPDX-License-Identifier: Apache-2.0 -->
# Design before unblinding

Work from the engine checkout. Read the relevant benchmark protocol and record every dataset or label previously inspected, including by parallel workers. Compare the strongest competing explanations. Identify which observation would change the decision. For example, separate search from ranking by retaining pre-ranking poses and comparing a fixed pose pool under both scorers.

For paired redocking copy [the example](assets/plan.json) to a new experiment directory outside the checkout. Replace every example value. Use canonical system identities in the form [panel/]complex. Case and panel prefixes do not make a complex independent. Use a single unambiguous complex key per structure. Seeds must be unsigned 64-bit integers. For confirmation include dataset, exposure_ledger, analysis_script and reviewed_protocol as lowercase SHA-256 digests. Check the attachments against the digests independently. Before running, review sequence and scaffold overlap independently, and join seeds within systems. For confirmation include an independent exposure ledger, sign-off on exclusions, sample size justification, protocol revision, budget, immutable input hashes and a prespecified analysis script. Tie all attachments to the plan by digest.

Run `python3 -m scripts.research plan /path/to/plan.json` from the checked-out engine. Commit the returned digest and plan to a reviewed, time-stamped location BEFORE seeing outcomes. Preserve amendments separately. Validation checks structure, known overlap, pairing, alpha and zero margin. It cannot establish historical blindness or statistical power. Use the provenance skill for collection.

For screening use the existing screening protocol with compound identity and target dependence. Do not apply the redocking validator to screening. Define ties, failed outputs, multiplicity and joint physical validity before evaluation. Keep exploratory results separate from confirmatory claims. A locally generated timestamp alone cannot establish preregistration.

After execution export the evaluator's outcomes as a JSON object containing plan_sha256, endpoint copied exactly from the frozen plan, and rows as an array. Retain the evaluator version, raw result digests and ledger digest independently. Each row has arm (reference or candidate), system, integer seed, status (ok, failed, timeout, missing) and Boolean hit. A lost output still needs a row with hit false. Run `python3 -m scripts.research pairs "$PLAN" "$PRE_RUN_PLAN_SHA" "$LEDGER" "$LEDGER_SHA"` before inference. It checks both arms against the full grid and returns raw hits, denominators, status counts and a completion flag. Independently validate each hit against the same ranked pose in the scientific evaluator. This check does not compute RMSD, confidence intervals or a noninferiority verdict.
