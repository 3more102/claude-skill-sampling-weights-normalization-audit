#!/usr/bin/env python3
"""Audit explicit per-group nonnegative decimal weight totals."""
import argparse
import json
import os
import re
import stat
import sys

LIMIT=2*1024*1024
MAX_GROUPS=256
MAX_MEMBERS=50000
SCALE=10**12
MAX_WEIGHT=10**12
MAX_TARGET=MAX_MEMBERS*MAX_WEIGHT
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
DECIMAL=re.compile(r"(0|[1-9][0-9]{0,16})(?:\.([0-9]{1,12}))?\Z")
ORDER={"PASS":0,"REVIEW":1,"FAIL":2}


class Invalid(ValueError):
    pass


def fingerprint(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def read_regular(path):
    if os.name!="posix" or not all(hasattr(os,x) for x in ("O_NOFOLLOW","O_NONBLOCK")):
        raise Invalid("POSIX nofollow/nonblock required")
    before=os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size>LIMIT:
        raise Invalid("input must be a regular nonsymlink file at most 2 MiB")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        opened=os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or fingerprint(before)!=fingerprint(opened):
            raise Invalid("file identity or metadata changed before open")
        chunks=[];size=0
        while size<=LIMIT:
            c=os.read(fd,min(65536,LIMIT+1-size))
            if not c:break
            chunks.append(c);size+=len(c)
        after=os.fstat(fd)
        if (size>LIMIT or size!=opened.st_size or fingerprint(opened)!=fingerprint(after)
                or fingerprint(opened)!=fingerprint(os.lstat(path))):
            raise Invalid("file changed while reading or exceeds size limit")
        return b"".join(chunks).decode("utf-8")
    finally:
        os.close(fd)


def pairs(p):
    result={}
    for k,v in p:
        if k in result:raise Invalid("duplicate JSON key")
        result[k]=v
    return result


def invalid_number(_):
    raise Invalid("JSON float or nonfinite number is forbidden")


def small_int(raw):
    if len(raw)>3:raise Invalid("unexpected JSON integer")
    return int(raw)


def fields(obj,keys):
    if type(obj) is not dict or set(obj)!=set(keys):
        raise Invalid("unexpected or missing object fields")


def identifier(x):
    if type(x) is not str or not ID.fullmatch(x):raise Invalid("invalid identifier")
    return x


def amount(x,limit):
    if type(x) is not str or not (m:=DECIMAL.fullmatch(x)):
        raise Invalid("weights/targets must be nonnegative decimal strings with at most 12 fractional digits")
    whole,frac=m.groups()
    n=int(whole)*SCALE+int((frac or "").ljust(12,"0"))
    if n>limit*SCALE:raise Invalid("decimal value exceeds bound")
    return n


def fmt(n):
    whole,frac=divmod(abs(n),SCALE)
    return ("-" if n<0 else "")+str(whole)+("." + f"{frac:012d}".rstrip("0") if frac else "")


def array(xs,minimum,maximum):
    if type(xs) is not list or not minimum<=len(xs)<=maximum:
        raise Invalid("array count outside supported bounds")
    return xs


def audit(data):
    fields(data,("schema_version","groups"))
    if type(data["schema_version"]) is not int or data["schema_version"]!=1:
        raise Invalid("schema_version must be integer 1")
    seen_groups=set();seen_members=set();out=[]
    for group in array(data["groups"],1,MAX_GROUPS):
        fields(group,("id","target","expected_members","weights"))
        gid=identifier(group["id"])
        if gid in seen_groups:raise Invalid("duplicate group ID")
        seen_groups.add(gid)
        target=None if group["target"] is None else amount(group["target"],MAX_TARGET)
        if target==0:raise Invalid("normalization target must be positive")
        expected=[identifier(m) for m in array(group["expected_members"],1,MAX_MEMBERS)]
        members=set(expected)
        if len(expected)!=len(members) or seen_members.intersection(members):
            raise Invalid("duplicate sample ID within/across groups")
        seen_members.update(members)
        if len(seen_members)>MAX_MEMBERS:raise Invalid("total member count exceeds supported bound")
        weights={}
        for record in array(group["weights"],0,MAX_MEMBERS):
            fields(record,("id","weight"))
            sid=identifier(record["id"])
            if sid not in members:raise Invalid("weight refers to undeclared group member")
            if sid in weights:raise Invalid("duplicate assigned weight")
            value=None if record["weight"] is None else amount(record["weight"],MAX_WEIGHT)
            weights[sid]=value
        missing=[x for x in expected if x not in weights]
        unknown=[x for x in expected if x in weights and weights[x] is None]
        observed=sum(v for v in weights.values() if v is not None)
        complete=not(missing or unknown)
        status="PASS";codes=[]
        if target is None:
            status="REVIEW";codes.append("TARGET_UNKNOWN")
        if not complete:
            status="REVIEW";codes.append("MISSING_OR_UNKNOWN_MEMBERS")
        if target is not None:
            if observed>target:
                status="FAIL";codes.append("SUM_EXCEEDS_TARGET")
            elif complete and observed!=target:
                status="FAIL";codes.append("SUM_BELOW_TARGET")
            elif complete:
                codes.append("EXACT_SUM_MATCH")
            elif observed+(len(missing)+len(unknown))*MAX_WEIGHT*SCALE<target:
                status="FAIL";codes.append("TARGET_UNREACHABLE_WITHIN_BOUND")
        out.append(dict(id=gid,status=status,codes=codes,
                        target=None if target is None else fmt(target),known_sum=fmt(observed),
                        remaining_to_target=None if target is None else fmt(target-observed),
                        expected_count=len(expected),known_count=len(expected)-len(missing)-len(unknown),
                        missing_members=missing,unknown_members=unknown))
    status=max((g["status"] for g in out),key=ORDER.get)
    return dict(status=status,groups=out)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    ns=parser.parse_args()
    try:
        data=json.loads(read_regular(ns.manifest),object_pairs_hook=pairs,
                        parse_int=small_int,parse_float=invalid_number,parse_constant=invalid_number)
        result=audit(data)
    except OSError:
        result=dict(status="FAIL",groups=[],findings=[dict(code="INVALID_INPUT",message="Cannot read admitted input file")])
    except (ValueError,RecursionError) as exc:
        result=dict(status="FAIL",groups=[],findings=[dict(code="INVALID_INPUT",message=str(exc))])
    print(json.dumps(result,indent=2,ensure_ascii=True))
    return ORDER[result["status"]]


if __name__=="__main__":
    sys.exit(main())
