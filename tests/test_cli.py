import copy
from fractions import Fraction
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/".claude/skills/sampling-weights-normalization-audit/scripts/audit.py"
BASE=json.loads((ROOT/"examples/pass.json").read_text())


class AuditTests(unittest.TestCase):
    def invoke(self,path):
        p=subprocess.run([sys.executable,str(CLI),str(path)],capture_output=True,text=True,timeout=5)
        self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual(p.returncode,{"PASS":0,"REVIEW":1,"FAIL":2}[r["status"]])
        return r

    def run_data(self,data):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"manifest.json"
            p.write_text(data if isinstance(data,str) else json.dumps(data))
            return self.invoke(p)

    def invalid(self,data):
        r=self.run_data(data)
        self.assertEqual(r["status"],"FAIL");self.assertEqual(r["findings"][0]["code"],"INVALID_INPUT")

    def test_examples(self):
        for s in ("pass","review","fail"):
            self.assertEqual(self.invoke(ROOT/f"examples/{s}.json")["status"],s.upper())

    def test_exact(self):
        r=self.run_data(BASE)
        self.assertEqual([g["known_sum"] for g in r["groups"]],["1","100"])
        self.assertEqual([g["remaining_to_target"] for g in r["groups"]],["0","0"])

    def test_missing_and_null(self):
        d=copy.deepcopy(BASE);d["groups"][0]["weights"].pop(0);d["groups"][0]["weights"][0]["weight"]=None
        r=self.run_data(d)
        self.assertEqual(r["status"],"REVIEW")
        self.assertEqual(r["groups"][0]["missing_members"],["a"])
        self.assertEqual(r["groups"][0]["unknown_members"],["b"])

    def test_unknown_target(self):
        d=copy.deepcopy(BASE);d["groups"][0]["target"]=None
        self.assertEqual(self.run_data(d)["status"],"REVIEW")

    def test_partial_equal(self):
        d=copy.deepcopy(BASE);d["groups"][0]["weights"].pop()
        self.assertEqual(self.run_data(d)["status"],"REVIEW")

    def test_partial_exceeds(self):
        d=copy.deepcopy(BASE);d["groups"][0]["weights"][2]["weight"]=None
        d["groups"][0]["weights"][0]["weight"]="0.333333333334"
        r=self.run_data(d)
        self.assertEqual(r["status"],"FAIL")
        self.assertIn("SUM_EXCEEDS_TARGET",r["groups"][0]["codes"])
        self.assertEqual(r["groups"][0]["remaining_to_target"],"-0.000000000001")

    def test_partial_unreachable(self):
        d=copy.deepcopy(BASE);d["groups"][0]["target"]="3000000000000"
        d["groups"][0]["weights"].pop()
        r=self.run_data(d)
        self.assertEqual(r["status"],"FAIL")
        self.assertIn("TARGET_UNREACHABLE_WITHIN_BOUND",r["groups"][0]["codes"])

    def test_complete_below(self):
        d=copy.deepcopy(BASE);d["groups"][0]["weights"][0]["weight"]="0.333333333332"
        self.assertIn("SUM_BELOW_TARGET",self.run_data(d)["groups"][0]["codes"])

    def test_zero_target_invalid(self):
        d=copy.deepcopy(BASE);d["groups"][0]["target"]="0"
        self.invalid(d)

    def test_duplicate_groups(self):
        d=copy.deepcopy(BASE);d["groups"].append(d["groups"][0]);self.invalid(d)

    def test_duplicate_members(self):
        d=copy.deepcopy(BASE);d["groups"][0]["expected_members"].append("a");self.invalid(d)
        d=copy.deepcopy(BASE);d["groups"][1]["expected_members"].append("a");self.invalid(d)

    def test_unknown_member_or_cross_assignment(self):
        for x in ("z","d"):
            d=copy.deepcopy(BASE);d["groups"][0]["weights"][0]["id"]=x;self.invalid(d)

    def test_duplicate_assignment(self):
        d=copy.deepcopy(BASE);d["groups"][0]["weights"].append(d["groups"][0]["weights"][0]);self.invalid(d)

    def test_invalid_decimals(self):
        for x in ("-1","-0","1e0","+1"," 1","01",".5","1.","1.0000000000001","1000000000001","NaN",1,False,1.1):
            d=copy.deepcopy(BASE);d["groups"][0]["weights"][0]["weight"]=x
            with self.subTest(x=x):self.invalid(d)

    def test_invalid_json_and_schema(self):
        for raw in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}', '{"a":1e0}', '{}', '[]'):
            self.invalid(raw)
        d=copy.deepcopy(BASE); d["groups"]=[];self.invalid(d)
        d=copy.deepcopy(BASE); d["schema_version"]=True;self.invalid(d)
        d=copy.deepcopy(BASE); d["groups"][0]["extra"]=1;self.invalid(d)

    def test_large_exact_total(self):
        d=dict(schema_version=1,groups=[dict(id="g",target="2000000000000",expected_members=["a","b"],
               weights=[dict(id=x,weight="1000000000000") for x in ("a","b")])])
        self.assertEqual(self.run_data(d)["status"],"PASS")

    @unittest.skipUnless(os.name=="posix","POSIX only")
    def test_safe_paths(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);p=d/"link";p.symlink_to(ROOT/"examples/pass.json");fifo=d/"fifo";os.mkfifo(fifo)
            big=d/"big";big.write_bytes(b" "*(2*1024*1024+1))
            for x in (d,p,fifo,big,d/"missing"):
                r=self.invoke(x);self.assertEqual(r["findings"][0]["code"],"INVALID_INPUT")
                self.assertNotIn(str(x),json.dumps(r))

    @unittest.skipUnless(os.name=="posix","POSIX only")
    def test_replace_during_read(self):
        spec=importlib.util.spec_from_file_location("audit_helper",CLI)
        h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"a";q=Path(t)/"b";p.write_text("a");q.write_text("a")
            original=os.read;changed=False
            def read(fd,n):
                nonlocal changed
                x=original(fd,n)
                if not changed:os.replace(q,p);changed=True
                return x
            with mock.patch.object(h.os,"read",read):
                with self.assertRaises(h.Invalid):h.read_regular(p)

    def test_seeded_fraction_oracle(self):
        rng=random.Random(11229)
        for case in range(64):
            weights=[f"{rng.randrange(100)}.{rng.randrange(1000000):06d}" for _ in range(rng.randint(1,12))]
            total=sum(map(Fraction,weights))
            if total==0:weights[0]="1";total=Fraction(1)
            def decimal(f):
                f*=10**12;self.assertEqual(f.denominator,1)
                whole,frac=divmod(f.numerator,10**12)
                return f"{whole}.{frac:012d}"
            ids=[f"s{i}" for i in range(len(weights))]
            group=dict(id="g",target=decimal(total),expected_members=ids,
                       weights=[dict(id=i,weight=w) for i,w in zip(ids,weights)])
            rng.shuffle(group["weights"])
            d=dict(schema_version=1,groups=[group])
            r=self.run_data(d);self.assertEqual(r["status"],"PASS",case)
            self.assertEqual(Fraction(r["groups"][0]["known_sum"]),total)
            group["target"]=decimal(total+Fraction(1,10**12))
            self.assertEqual(self.run_data(d)["status"],"FAIL",case)
            group["target"]=decimal(total);group["weights"].pop()
            self.assertEqual(self.run_data(d)["status"],"REVIEW",case)


if __name__=="__main__":unittest.main()
