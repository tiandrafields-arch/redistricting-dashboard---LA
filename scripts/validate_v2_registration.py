"""Verify normalized district registration against raw SOS sheets, and extract parish detail.
Run from the repository root with openpyxl and xlrd. No source file is modified.
"""
from pathlib import Path
import csv, json, re
import openpyxl, xlrd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data/processed"
data=json.loads((OUT/"v2_registration_2026.json").read_text())
FIELDS=["district","total","white","black","other_race","democratic","republican","no_party","other_party","male","female","sex_unknown","age_18_20","age_21_34","age_35_44","age_45_54","age_55_64","age_65_plus","age_unknown"]
GROUPS=data["groups"]
def val(x):
    if isinstance(x,bool): raise ValueError("Boolean count")
    if isinstance(x,str): x=x.strip().replace(",","")
    y=int(float(x))
    if y<0 or float(x)!=y: raise ValueError("Invalid count "+str(x))
    return y
def district(x):
    try:
        n=val(x)
        return n if 1<=n<=6 else None
    except (ValueError,TypeError,OverflowError): return None
def workbook(path):
    if path.suffix==".xls":
        w=xlrd.open_workbook(path.as_posix())
        return [[w.sheet_by_index(i).row_values(j) for j in range(w.sheet_by_index(i).nrows)] for i in range(6)]
    w=openpyxl.load_workbook(path,read_only=True,data_only=True)
    return [list(s.values) for s in list(w.worksheets)[:6]]
def at(row,n):
    return row[n] if len(row)>n else None
def race(row):
    v=[val(at(row,i)) for i in range(2,22)]
    assert all(v[i]==sum(v[i+1:i+4]) for i in (0,4,8,12,16))
    assert v[0]==sum(v[i] for i in (4,8,12,16))
    return dict(zip(FIELDS[1:9],[*v[:4],v[4],v[8],v[12],v[16]]))
def age(row):
    v=[val(at(row,i)) for i in range(3,14)]
    assert v[0]==sum(v[1:4])==sum(v[4:])
    return dict(zip(["total",*FIELDS[9:]],v))
def parse(rows,dc,fn):
    out={}
    for row in rows:
        d=district(at(row,dc))
        if d is None: continue
        r=fn(row)
        if d in out: raise ValueError("Duplicate district")
        out[d]=r
    assert set(out)==set(range(1,7))
    return out
def reconcile(x):
    for g in GROUPS.values(): assert sum(x[k] for k in g)==x["total"]
def key(s): return re.sub("[^a-z]","",str(s).lower().removesuffix(" parish"))
parishes=json.loads((OUT/"v2_parish_transfers_2024_2026.json").read_text())["parishes"]
lookup={key(p["name"]):p["code"] for p in parishes}
def parish(x):
    if x is None: return None
    s=str(x).strip()
    if not s or "total" in s.lower(): return None
    k=key(s)
    if k in lookup: return lookup[k]
    if k.endswith("parish") and k[:-6] in lookup:return lookup[k[:-6]]
    if k.startswith("par") and k[3:] in lookup:return lookup[k[3:]]
    try:
        c=str(val(s)).zfill(2)
        if c in lookup.values():return c
    except (ValueError,TypeError,OverflowError):pass
    m=re.search(r"(?:^|[-\s])(\d{2})$",s)
    if m and m[1] in lookup.values():return m[1]
    return None
def detail(rows,dc,pc,fn):
    out={}; d=None
    for row in rows:
        x=at(row,dc)
        nd=district(x)
        if nd: d=nd
        elif x not in (None,""):
            m=re.fullmatch(r"(?:cong(?:ressional)?(?: district)?|district)\s*0?([1-6])",str(x).strip(),re.I)
            if m:d=int(m[1])
        p=parish(at(row,pc))
        if d is None or p is None:continue
        try:r=fn(row)
        except (ValueError,TypeError):continue
        if (d,p) in out: raise ValueError(f"Duplicate parish district {d} {p}")
        out[d,p]=r
    return out
result=[]
for date,path in data["sources"].items():
    sheets=workbook(ROOT/path)
    rp=parse(sheets[2],1,race);sa=parse(sheets[4],2,age)
    for d in rp:
        assert rp[d]["total"]==sa[d]["total"]
        row={**rp[d],**sa[d]};reconcile(row)
        expected=next(r for r in data["rows"] if r["date"]==date and r["district"]==d)
        assert row=={k:expected[k] for k in FIELDS[1:]},(date,d,row,expected)
    print(f"PASS {date}: all six district race, party, sex and age rows match raw workbook")
    a=detail(sheets[3],0,1,race);b=detail(sheets[5],1,2,age)
    if set(a)!=set(b) or len(a)!=(82 if date=="2026-05-01" else 79):
        raise ValueError(f"Parish detail membership differs: {date} race={len(a)} sex={len(b)}; unmatched={sorted(set(a)^set(b))[:20]}")
    for d,p in sorted(a):
        assert a[d,p]["total"]==b[d,p]["total"]
        r={**a[d,p],**b[d,p]};reconcile(r)
        result.append({"date":date,"plan":"2024" if date=="2026-05-01" else "2026","parish_code":p,"district":d,**r})
    for d in rp:
        records=[r for r in result if r["date"]==date and r["district"]==d]
        for k in FIELDS[1:]:assert sum(r[k] for r in records)==({**rp[d],**sa[d]})[k],(date,d,k)
    print(f"PASS {date}: {len(a)} parish and district detail rows reconcile")
with (OUT/"v2_registration_parish_district_2026.csv").open("w",newline="",encoding="utf-8") as dest:
    w=csv.DictWriter(dest,fieldnames=["date","plan","parish_code",*FIELDS]);w.writeheader();w.writerows(result)
