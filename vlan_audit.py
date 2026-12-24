"""Offline synthetic VLAN trunk consistency analysis; no network access."""
import argparse
import json
from pathlib import Path
import sys

MAX_SNAPSHOT_BYTES = 1_048_576

def exact_keys(value, expected, label):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError(f'{label} must contain exactly {sorted(expected)}')

def name_part(value, label):
    if not isinstance(value, str) or not value or value != value.strip() or ':' in value or any(ord(c) < 32 for c in value):
        raise ValueError(f'invalid {label}: use a nonempty name without colon or control characters')
    return value

def vlan_set(items, label):
    if not isinstance(items, list):
        raise ValueError(f'{label} must be a list')
    result = {vlan(item) for item in items}
    if len(result) != len(items):
        raise ValueError(f'{label} contains duplicate VLAN IDs')
    return result

def unique_object(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise ValueError(f'duplicate JSON key: {key}')
        obj[key] = value
    return obj

def reject_constant(value):
    raise ValueError(f'nonstandard JSON constant: {value}')

def read_snapshot(path):
    with path.open('rb') as stream:
        raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError('snapshot exceeds 1 MiB')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique_object, parse_constant=reject_constant)

def vlan(v):
    if type(v) is not int or not 1 <= v <= 4094:
        raise ValueError("VLAN ID must be integer 1–4094")
    return v

def parse_snapshot(data):
    exact_keys(data, ("switches", "links"), "snapshot")
    if not isinstance(data["switches"], dict) or not data["switches"]:
        raise ValueError("switches must be a nonempty mapping")
    if not isinstance(data["links"], list):
        raise ValueError("links must be a list")
    endpoints = {}
    for name, sw in data["switches"].items():
        name_part(name, "switch name")
        exact_keys(sw, ("vlans", "ports"), f"switch {name}")
        if not isinstance(sw["ports"], dict):
            raise ValueError(f"ports must be a mapping: {name}")
        active = vlan_set(sw["vlans"], "defined VLANs")
        for port, cfg in sw["ports"].items():
            name_part(port, "port name")
            if not isinstance(cfg, dict) or cfg.get("mode") not in ("access", "trunk"):
                raise ValueError(f"invalid port mode: {name}:{port}")
            mode = cfg["mode"]
            if mode == "access":
                exact_keys(cfg, ("mode", "access_vlan"), f"{name}:{port}")
                config = {"mode": mode, "access": vlan(cfg["access_vlan"]), "active": active}
            else:
                exact_keys(cfg, ("mode", "native", "allowed"), f"{name}:{port}")
                config = {"mode": mode, "native": vlan(cfg["native"]),
                          "allowed": vlan_set(cfg["allowed"], "allowed VLANs"), "active": active}
            endpoints[f"{name}:{port}"] = config
    seen = set()
    links = []
    for link in data["links"]:
        exact_keys(link, ("a", "b"), "link")
        if not isinstance(link["a"], str) or not isinstance(link["b"], str):
            raise ValueError("each link requires string a and b")
        a,b = link["a"], link["b"]
        if a == b or a not in endpoints or b not in endpoints:
            raise ValueError("link must join two known distinct ports")
        if a.split(":", 1)[0] == b.split(":", 1)[0]:
            raise ValueError("link must connect two different switches")
        if a in seen or b in seen:
            raise ValueError("port appears in multiple links")
        seen.update((a,b))
        links.append((a,b))
    return endpoints, links

def audit(data):
    eps, links = parse_snapshot(data)
    results = []
    for a,b in links:
        x,y = eps[a],eps[b]
        issues = []
        def issue(code, **evidence):
            issues.append({"code":code, **evidence})
        if x["mode"] != y["mode"]:
            issue("MODE_MISMATCH", a_mode=x["mode"], b_mode=y["mode"])
        if x["mode"] == y["mode"] == "trunk":
            if x["native"] != y["native"]:
                issue("NATIVE_VLAN_MISMATCH", a_native=x["native"], b_native=y["native"])
            if x["allowed"] != y["allowed"]:
                issue("ALLOWED_VLAN_MISMATCH",
                      only_a=sorted(x["allowed"]-y["allowed"]),
                      only_b=sorted(y["allowed"]-x["allowed"]))
            common=sorted(x["allowed"] & y["allowed"] & x["active"] & y["active"])
        elif x["mode"] == y["mode"] == "access":
            common=[]
            if x["access"] != y["access"]:
                issue("ACCESS_VLAN_MISMATCH",a_vlan=x["access"],b_vlan=y["access"])
        else:
            common=[]
        for endpoint,cfg in [(a,x),(b,y)]:
            if cfg["mode"] == "trunk":
                absent=sorted(cfg["allowed"]-cfg["active"])
                if absent:
                    issue("ALLOWED_VLAN_NOT_DEFINED",endpoint=endpoint,vlans=absent)
                if cfg["native"] not in cfg["active"]:
                    issue("NATIVE_VLAN_NOT_DEFINED",endpoint=endpoint,vlan=cfg["native"])
                if cfg["native"] not in cfg["allowed"]:
                    issue("NATIVE_VLAN_NOT_ALLOWED",endpoint=endpoint,vlan=cfg["native"])
            elif cfg["access"] not in cfg["active"]:
                issue("ACCESS_VLAN_NOT_DEFINED",endpoint=endpoint,vlan=cfg["access"])
        results.append({"a":a,"b":b,"status":"FAIL" if issues else "PASS",
                        "common_defined_allowed_vlans":common,"issues":issues})
    return {"model":"offline configuration comparison only; not live connectivity",
            "links":results,"failed_links":sum(r["status"]=="FAIL" for r in results)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",type=Path)
    args=p.parse_args()
    try:
        result=audit(read_snapshot(args.snapshot))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Invalid snapshot: {exc}",file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return int(result["failed_links"] > 0)

if __name__ == "__main__":
    sys.exit(main())
