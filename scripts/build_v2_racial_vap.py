"""Inspect the Legislature's matching block allocation and enacted district assignment files.
No demographics are inferred from registration or land area. Review the actual schema
before publishing any counts. Sources are linked from the two official Legislature indexes.
"""
from pathlib import Path
from urllib.request import urlopen,Request
from zipfile import ZipFile
from io import BytesIO
import hashlib,json,csv,re,collections
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"test-output"
OUT.mkdir(exist_ok=True)
URLS={"block_data":"https://redist.legis.la.gov/2025%201RS/BlockEqu/LA_2026_01_BLOCK_DATA.zip","assignment":"https://redist.legis.la.gov/2026_Files/Act2Congress/Block%20Equivalency%20File/Block%20Equlivancy%20File%20-%20Act%202%20(2026%20RS%20-%20Congress).txt"}
def get(url):
    with urlopen(Request(url,headers={"User-Agent":"Civic Lens Data research"}),timeout=60) as r:
        return r.read()
def main():
    data=get(URLS["block_data"])
    assignments=get(URLS["assignment"])
    report={"sources":{k:{"url":URLS[k],"sha256":hashlib.sha256(v).hexdigest(),"bytes":len(v)} for k,v in [("block_data",data),("assignment",assignments)]}}
    with ZipFile(BytesIO(data)) as z:
        report["members"]=[{"name":x.filename,"bytes":x.file_size} for x in z.infolist()]
        for name in z.namelist():
            if name.lower().endswith((".txt",".csv",".tsv",".dat")):
                with z.open(name) as stream:
                    preview=stream.read(18000).decode("utf-8-sig",errors="replace").splitlines()[:5]
                report.setdefault("headers",[]).append({"name":name,"lines":preview})
    report["assignment_preview"]=assignments.decode("utf-8-sig",errors="replace").splitlines()[:4]
    # Verify the exact input bytes already reviewed; no raw registration data is published.
    assert report["sources"]["block_data"]["sha256"]=="3db8fde596616f415d5f9395dd3509a1f9c49bfe7631ce9752f14db16348dda2"
    assert report["sources"]["assignment"]["sha256"]=="5bf68470373058119021d2fabe498409f21fc522b67109b3623a0be4af59ff79"
    by_block={}
    for line in assignments.decode("utf-8-sig").splitlines():
        if not line.strip():continue
        block,cd=line.split()
        assert block not in by_block and int(cd) in range(1,7),(block,cd)
        by_block[block]=int(cd)
    fields=["TOT_POP","VAP_TOTAL","VAP_WHITE","VAP_BLACK","VAP_ASIAN","VAP_AMIND","VAP_OTHER","VAP_HISPANIC"]
    counts=collections.defaultdict(collections.Counter)
    seen=set();missing=[];duplicate=[];nonpartition=0
    with ZipFile(BytesIO(data)) as z:
        from io import TextIOWrapper
        with z.open("LA_2026_01_BLOCK_DATA.txt") as stream:
            for row in csv.DictReader(TextIOWrapper(stream,encoding="utf-8-sig",newline="")):
                code=row["BLOCK_CODE"].strip()
                if code in seen:duplicate.append(code)
                seen.add(code)
                if code not in by_block:
                    missing.append(code);continue
                vals={k:int(row[k]) for k in fields}
                assert all(v>=0 for v in vals.values())
                assert vals["VAP_TOTAL"]<=vals["TOT_POP"]
                if vals["VAP_TOTAL"]!=sum(vals[k] for k in fields[2:]):nonpartition+=1
                counts[by_block[code]].update(vals)
    report["join"]={"assignment_rows":len(by_block),"unique_data_blocks":len(seen),"unmatched_data_rows":len(missing),"unmatched_assignments":len(set(by_block)-seen),"duplicate_data_codes":len(duplicate),"nonpartition_rows":nonpartition,"missing_sample":missing[:8],"duplicate_sample":duplicate[:8]}
    report["district_totals"]=[{"district":i,**dict(counts[i])} for i in range(1,7)]
    report["statewide"]={k:sum(counts[d][k] for d in range(1,7)) for k in fields}
    print("BLOCK AGGREGATION",json.dumps({k:report[k] for k in ("join","district_totals","statewide")},separators=(",",":")))
    assert not missing and not duplicate and set(by_block)==seen,report["join"]
    expected=[(776249,603226),(776248,598884),(776355,586663),(776337,590468),(776285,597119),(776283,594188)]
    for d,(pop,vap) in enumerate(expected,1):
        assert (counts[d]["TOT_POP"],counts[d]["VAP_TOTAL"])==(pop,vap),(d,counts[d])
    for k,v in {"TOT_POP":4657757,"VAP_TOTAL":3570548,"VAP_WHITE":2124511,"VAP_BLACK":1115769,"VAP_HISPANIC":223662}.items():
        assert report["statewide"][k]==v,(k,report["statewide"][k],v)
    published=json.loads((ROOT/"data/processed/v2_fixed_census_population.json").read_text())
    if "racial_vap_sources" in published:
        for row in published["rows"]:
            c=counts[row["district"]]
            assert row["white_vap_2026"]==c["VAP_WHITE"]
            assert row["black_vap_2026"]==c["VAP_BLACK"]
            assert row["remaining_vap_2026"]==sum(c[k] for k in ("VAP_ASIAN","VAP_AMIND","VAP_OTHER"))
            assert row["hispanic_vap_2026"]==c["VAP_HISPANIC"]
    print("PASS: exact block assignment join, six enacted district controls and statewide race controls")
    print(json.dumps(report,indent=2))
    (OUT/"v2-racial-vap-review.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
