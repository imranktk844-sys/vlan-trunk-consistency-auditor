import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from vlan_audit import audit, MAX_SNAPSHOT_BYTES

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/branch_switches.json"

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURE.read_text())
    def codes(self, index=1):
        return {i["code"] for i in audit(self.data)["links"][index]["issues"]}
    def port(self):
        return self.data["switches"]["access-b"]["ports"]["Gi0/1"]
    def test_one_pass_one_fail(self):
        result = audit(self.data)
        self.assertEqual([r["status"] for r in result["links"]], ["PASS","FAIL"])
        self.assertEqual(result["failed_links"],1)
    def test_native_mismatch(self):
        self.assertIn("NATIVE_VLAN_MISMATCH",self.codes())
    def test_allowed_asymmetry(self):
        self.assertIn("ALLOWED_VLAN_MISMATCH",self.codes())
    def test_intersection(self):
        self.assertEqual(audit(self.data)["links"][1]["common_defined_allowed_vlans"],[10,99])
    def test_missing_vlan(self):
        self.port()["allowed"].append(20)
        self.assertIn("ALLOWED_VLAN_NOT_DEFINED",self.codes())
    def test_native_not_allowed(self):
        self.port()["allowed"].remove(30)
        self.assertIn("NATIVE_VLAN_NOT_ALLOWED",self.codes())
    def test_native_not_defined(self):
        self.port()["native"]=50
        self.assertIn("NATIVE_VLAN_NOT_DEFINED",self.codes())
    def test_mode_mismatch(self):
        self.port().clear()
        self.port().update(mode="access",access_vlan=10)
        self.assertIn("MODE_MISMATCH",self.codes())
    def test_reject_invalid_id(self):
        self.port()["native"]=True
        with self.assertRaises(ValueError): audit(self.data)
    def test_reject_unknown_port(self):
        self.data["links"][1]["b"]="access-b:wrong"
        with self.assertRaises(ValueError): audit(self.data)
    def test_duplicate_link_rejected(self):
        self.data["links"].append(copy.deepcopy(self.data["links"][0]))
        with self.assertRaises(ValueError): audit(self.data)
    def test_cli_fault_exit(self):
        r=subprocess.run([sys.executable,str(ROOT/"vlan_audit.py"),str(FIXTURE)],capture_output=True,text=True,check=False)
        self.assertEqual(r.returncode,1)
        self.assertEqual(json.loads(r.stdout)["failed_links"],1)
    def test_cli_invalid_exit(self):
        r=subprocess.run([sys.executable,str(ROOT/"vlan_audit.py"),str(ROOT/"no-file.json")],capture_output=True,text=True,check=False)
        self.assertEqual(r.returncode,2)
    def test_healthy_cli_exit(self):
        fixture = ROOT / "fixtures/healthy_branch_switches.json"
        result = subprocess.run([sys.executable, str(ROOT/"vlan_audit.py"), str(fixture)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["failed_links"], 0)
    def access_pair(self, a_vlan=10, b_vlan=10, b_defined=(10,20)):
        return {"switches": {"a": {"vlans": [10,20], "ports": {"p": {"mode":"access","access_vlan":a_vlan}}},
                             "b": {"vlans": list(b_defined), "ports": {"p": {"mode":"access","access_vlan":b_vlan}}}},
                "links": [{"a":"a:p","b":"b:p"}]}
    def test_access_matching(self):
        self.assertEqual(audit(self.access_pair())["links"][0]["status"], "PASS")
    def test_access_mismatch(self):
        self.assertEqual(audit(self.access_pair(b_vlan=20))["links"][0]["issues"][0]["code"],"ACCESS_VLAN_MISMATCH")
    def test_access_not_defined(self):
        self.assertIn("ACCESS_VLAN_NOT_DEFINED", {i["code"] for i in audit(self.access_pair(b_defined=(20,)))["links"][0]["issues"]})
    def test_trunk_fault_on_mixed_mode_link(self):
        self.data["switches"]["distribution"]["ports"]["Gi1/0/2"] = {"mode":"access","access_vlan":10}
        self.port()["native"] = 40
        self.assertTrue({"MODE_MISMATCH","NATIVE_VLAN_NOT_DEFINED","NATIVE_VLAN_NOT_ALLOWED"} <= self.codes())
    def test_reject_unknown_field(self):
        self.port()["access_vlan"] = 10
        with self.assertRaises(ValueError): audit(self.data)
    def test_reject_duplicate_vlan_list(self):
        self.port()["allowed"].append(10)
        with self.assertRaises(ValueError): audit(self.data)
    def test_reject_vlan_string(self):
        self.port()["native"] = "30"
        with self.assertRaises(ValueError): audit(self.data)
    def test_reject_endpoint_name_colon(self):
        self.data["switches"]["access-b"]["ports"]["Gi:0/2"] = {"mode":"access","access_vlan":10}
        with self.assertRaises(ValueError): audit(self.data)
    def test_reject_link_same_switch(self):
        self.data["links"] = [{"a":"distribution:Gi1/0/1","b":"distribution:Gi1/0/2"}]
        with self.assertRaises(ValueError): audit(self.data)
    def test_reject_empty_switch_mapping(self):
        with self.assertRaises(ValueError): audit({"switches":{},"links":[]})
    def check_invalid_bytes(self, raw):
        with tempfile.TemporaryDirectory() as path:
            f=Path(path)/"invalid.json"
            f.write_bytes(raw)
            result=subprocess.run([sys.executable,str(ROOT/"vlan_audit.py"),str(f)],capture_output=True,text=True)
            self.assertEqual(result.returncode,2)
            self.assertIn("Invalid snapshot",result.stderr)
            self.assertNotIn("Traceback",result.stderr)
    def test_reject_duplicate_json_key(self):
        self.check_invalid_bytes(b'{"switches":{},"switches":{},"links":[]}')
    def test_reject_nested_duplicate_json_key(self):
        self.check_invalid_bytes(b'{"switches":{"a":{"vlans":[10],"vlans":[20],"ports":{}}},"links":[]}')
    def test_reject_invalid_utf8(self):
        self.check_invalid_bytes(b'\xff')
    def test_reject_oversize(self):
        self.check_invalid_bytes(b' '* (MAX_SNAPSHOT_BYTES+1))
    def test_reject_nonstandard_json_constant(self):
        self.check_invalid_bytes(b'{"switches":NaN,"links":[]}')
    def test_reject_deep_json(self):
        self.check_invalid_bytes(b'['*2000 + b'0' + b']'*2000)

if __name__ == "__main__":
    unittest.main()
