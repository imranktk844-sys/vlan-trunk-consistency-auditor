# VLAN Trunk Consistency Auditor 

AI-assisted offline CCNA-style lab. Compare a synthetic switch configuration snapshot to detect VLAN/trunk mismatches before investigating connectivity. No device login or packet capture.

## Run
Requires Python 3.10+, standard library only.

```bash
python vlan_audit.py fixtures/branch_switches.json
python vlan_audit.py fixtures/healthy_branch_switches.json
python -m unittest discover -s tests -v
```

The demo shows one matching trunk and one fault: the second trunk uses native VLAN 99 on the distribution switch and 30 on access-b; VLAN 20 is allowed only at the distribution end and VLAN 30 only at access-b. Output is JSON. Exit code 0 means no detected fault, 1 means a configuration mismatch, 2 means invalid input.

```
distribution -- Gi1/0/1 <-- matching trunk --> Gi0/1 access-a
             -- Gi1/0/2 <-- VLAN mismatch  --> Gi0/1 access-b
```

The snapshot describes switch VLAN lists, interface mode, access VLAN or native/allowed trunk VLANs and endpoint pairs. IDs are integers from 1 to 4094. The CLI checks asymmetric allowed VLANs, undefined VLANs, native mismatch, access mismatch and access/trunk mode mismatch. A common defined/allowed VLAN is not proof of forwarding: this lab does not simulate spanning tree, LACP, DTP, routing, ACLs, VLAN translation or physical status. Platform-specific defaults and exceptions are not modeled.

## Troubleshooting workflow

1. Start from a sanitized snapshot and record the reported links, codes and evidence.
2. For the demonstrated distribution/access-b fault, confirm the intended native VLAN and allowed VLAN list with the network owner. The lab's intended design is native VLAN 99 and allowed VLANs 10,20,99 at both ends. The access-b snapshot currently defines VLAN 30 instead of 20.
3. In a copy of the snapshot, align the definitions and allowed sets with the intended design (see `fixtures/healthy_branch_switches.json`). In a real change, review the business impact and use the approved maintenance process rather than blindly copying the sample.
4. Rerun the auditor. The healthy fixture produces two PASS links, zero failed links, and exit 0. That means configuration consistency in this model, not live traffic verification.

| Fault code | Check before remediation |
| --- | --- |
| MODE_MISMATCH | Confirm whether the link should use access or trunk mode. |
| NATIVE_VLAN_MISMATCH | Compare both native VLANs with the intended trunk design. |
| ALLOWED_VLAN_MISMATCH | Review which VLANs each side must carry. |
| ALLOWED_VLAN_NOT_DEFINED | Verify each allowed VLAN is intentionally defined on that switch. |
| NATIVE_VLAN_NOT_DEFINED / NATIVE_VLAN_NOT_ALLOWED | Review the local VLAN definitions and allowed list. |
| ACCESS_VLAN_MISMATCH / ACCESS_VLAN_NOT_DEFINED | Confirm access port role and VLAN on each side. |

## Input validation

The JSON file must be UTF-8 and at most 1 MiB. The input must have exact documented fields, unique keys, VLAN ID lists without duplicates, distinct switches for each link, and known port endpoints that appear in at most one link. A colon separates switch and port names; names cannot contain additional colons or control characters. Unexpected fields, nonstandard JSON constants, duplicate keys and malformed input yield exit 2. The audit operates only on links in the snapshot; an empty link list does not verify any real links.

## Verification

30 standard-library unit and CLI tests passed locally on Dec 24, 2026, including matching and mismatched access ports, mixed-mode trunk faults, malformed UTF-8, duplicate JSON keys, invalid types, oversized snapshots and healthy/fault CLI outcomes. Actual CLI output is in `DEMO.json` and `DEMO_HEALTHY.json`. Both Python 3.10 and 3.12 CI jobs ran all 30 tests and reported OK at commit `ea3d716` ([CI run 51529328147](https://github.com/imranktk844-sys/vlan-trunk-consistency-auditor/actions/runs/51529328147)). Public release verified on Dec 25, 2026. The follow-up main-branch [CI run 51529477244](https://github.com/imranktk844-sys/vlan-trunk-consistency-auditor/actions/runs/51529477244) also succeeded.
