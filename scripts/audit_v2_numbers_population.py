"""Read numeric Numbers fields and compare the reviewed VTD coverage.
This audit does not allocate unresolved VTD counts or establish a registration vintage.
"""
import csv,json,re
from pathlib import Path
from collections import Counter
from numbers_parser import Document
ROOT=Path(__file__).resolve().parents[1]
fields=["tot_pop","tot_black","tot_white","tot_hispan","vap_total","vap_black","vap_white","rvtotal","rvblack","rvdemtotal","rvreptotal"]
with (ROOT/"data/processed/v2_vtd_validation.csv").open(newline="") as f:review={r["vtd_geoid"]:r for r in csv.DictReader(f)}
def key(v):return str(v).strip().removesuffix(".0") if v is not None else ""
rows={}
for s in Document(str(ROOT/"Data/Registration/SB121_VTD_assignment.numbers")).sheets:
    for t in s.tables:
        header=None
        for row in t.rows(values_only=True):
            names=[key(x).lower() for x in row]
            if "geoid20" in names and "district" in names:
                header={x:i for i,x in enumerate(names) if x};continue
            if not header:continue
            k=key(row[header["geoid20"]])
            if k not in review:continue
            if k in rows:raise ValueError("Duplicate workbook row "+k)
            out={}
            for field in fields:
                try:
                    x=float(row[header[field]])
                    out[field]=int(x) if x>=0 and x==int(x) else None
                except (ValueError,TypeError,KeyError,IndexError,OverflowError):out[field]=None
            rows[k]=out
assert set(rows)==set(review)
report={"rows":len(rows),"numeric_coverage":{k:sum(r[k] is not None for r in rows.values()) for k in fields},"whole_matched_rows":sum(r["review_status"]=="agree" for r in review.values()),"uncertain_rows":sum(r["review_status"]!="agree" for r in review.values()),"numeric_totals":{k:sum(r[k] for r in rows.values()) if all(r[k] is not None for r in rows.values()) else None for k in fields},"unallocated_numeric_totals":{k:sum(r[k] for id,r in rows.items() if review[id]["review_status"]!="agree") if all(r[k] is not None for id,r in rows.items() if review[id]["review_status"]!="agree") else None for k in fields},"registration_vintage":"not established by reviewed workbook field names"}
print("NUMBERS NUMERIC AUDIT",json.dumps(report,sort_keys=True))
assert report["rows"]==3539 and report["uncertain_rows"]==578
