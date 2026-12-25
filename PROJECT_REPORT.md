# Project report — VLAN Trunk Consistency Auditor

**Objective:** Practice network troubleshooting by auditing offline snapshots for likely mismatches on switch links.

**Implementation:** Python models per-switch VLAN definitions and access/trunk port settings, validates endpoint pairs, compares native VLAN IDs and allowed VLAN sets, and reports sorted mismatch evidence. It rejects out-of-range IDs, unknown/duplicated link endpoints and unsupported modes. The input is bounded to 1 MiB.

**Demo:** The synthetic distribution/access-a link passes; distribution/access-b fails with native and allowed VLAN mismatch. See DEMO.json. Exit code 1 denotes the demonstrated fault, not program failure.

**Evidence:** 30 local unittest/CLI checks passed on Dec 24, 2026 (13 initial + 17 additional). Tests cover both trunk and access fault classes, mixed-mode checks, healthy CLI exit 0, fault exit 1 and invalid input exit 2. Actual healthy output: DEMO_HEALTHY.json (0 failures); fault output: DEMO.json (1 failure). Both GitHub Actions Python 3.10 and 3.12 jobs ran all 30 tests and reported OK at `ea3d716` ([run 51529328147](https://github.com/imranktk844-sys/vlan-trunk-consistency-auditor/actions/runs/51529328147)). No live switch access, traffic or physical links tested.

**Release readiness:** Strict schema, unique keys and VLAN IDs, UTF-8 and size validation, healthy fixture, and troubleshooting workflow are complete. Standalone GitHub repository is public as of Dec 25, 2026; the follow-up main-branch [CI run 51529477244](https://github.com/imranktk844-sys/vlan-trunk-consistency-auditor/actions/runs/51529477244) succeeded. The published lab contains only synthetic configuration snapshots, not live network data. AI-assisted implementation and test preparation.
