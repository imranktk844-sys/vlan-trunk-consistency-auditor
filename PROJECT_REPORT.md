# Project report — VLAN Trunk Consistency Auditor

**Objective:** Practice network troubleshooting by auditing offline snapshots for likely mismatches on switch links.

**Implementation:** Python models per-switch VLAN definitions and access/trunk port settings, validates endpoint pairs, compares native VLAN IDs and allowed VLAN sets, and reports sorted mismatch evidence. It rejects out-of-range IDs, unknown/duplicated link endpoints and unsupported modes. The input is bounded to 1 MiB.

**Demo:** The synthetic distribution/access-a link passes; distribution/access-b fails with native and allowed VLAN mismatch. See DEMO.json. Exit code 1 denotes the demonstrated fault, not program failure.

**Evidence:** 30 local unittest/CLI checks passed on Dec 24, 2026 (13 initial + 17 additional). Tests cover both trunk and access fault classes, mixed-mode checks, healthy CLI exit 0, fault exit 1 and invalid input exit 2. Actual healthy output: DEMO_HEALTHY.json (0 failures); fault output: DEMO.json (1 failure). The included Python 3.10/3.12 CI workflow has not been run remotely. No live switch access, traffic or physical links tested.

**Release readiness:** Strict schema, unique keys and VLAN IDs, UTF-8 and size validation, healthy fixture, and troubleshooting workflow are complete. Standalone GitHub repo, remote CI and public-exposure review remain pending. AI-assisted implementation and test preparation.
