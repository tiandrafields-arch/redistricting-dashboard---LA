"""Create a reviewed December 12 audited turnout release from two SOS workbooks.
Run only on the review branch after independently verifying the official published
post-election reports and their denominator coverage. Never run the official
House closeout collector or modify its files.
"""
import argparse, hashlib, json, re, sys
from pathlib import Path
from openpyxl import load_workbook
from zipfile import ZipFile
from xml.etree import ElementTree
from datetime import datetime
from collections import Counter
from build_november_participation import post_blocks, columns_total

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data/processed/v2_december_turnout_20261212.json"
BASE="https://electionstatistics.sos.la.gov/Data/Post_Election_Statistics/"
def source(path,url):
    with ZipFile(path) as z:
        text=ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml")).find(".//{*}oddFooter").text
    printed=re.search(r"Print Date: ([\d/: ]+(?:AM|PM))",text).group(1)
    stamp=datetime.strptime(printed,"%m/%d/%Y %I:%M:%S %p")
    if stamp.date().isoformat() < "2026-12-12":raise ValueError("Pre-election source")
    return {"url":url,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"printed_local":printed},stamp.date().isoformat()
def check_date(rows):
    if not any("12/12/2026" in str(v) for row in rows[:10] for v in row):
        raise ValueError("December 12 election date not present in report header")
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("statewide",type=Path);parser.add_argument("parish",type=Path)
    parser.add_argument("--denominator-scope",required=True,help="Exact reviewed SOS population/coverage definition, including no-election parishes")
    parser.add_argument("--audit-date",required=True,help="Verified registrar audit date YYYY-MM-DD, not just retrieval date")
    parser.add_argument("--reviewed",action="store_true",required=True,help="Confirm official source and audit/denominator review")
    parser.add_argument("--output",type=Path,default=OUT)
    a=parser.parse_args()
    if a.audit_date<"2026-12-12" or not re.fullmatch(r"202[67]-\d\d-\d\d",a.audit_date) or not a.denominator_scope.strip():raise ValueError("Missing review")
    sources=[]; dates=[]
    for path,url in ((a.statewide,BASE+"statewide/2026_1212_sta.xlsx"),(a.parish,BASE+"parish/2026_1212_par.xlsx")):
        s,d=source(path,url);sources.append(s);dates.append(d)
    if any(d<a.audit_date for d in dates):raise ValueError("Audit date after report date")
    w=load_workbook(a.statewide,read_only=True,data_only=True)
    rows=list(w.worksheets[0].values);check_date(rows)
    summary=post_blocks(rows,r"STATE|PAR \d{2}");total=summary.pop("STATE")
    parishes={k[-2:]:v for k,v in summary.items()}
    w.close()
    if not parishes or len(parishes)>64:raise ValueError("Invalid parish coverage")
    for i in (0,1):
        if columns_total(b[i] for b in parishes.values())!=total[i]:raise ValueError("Parish and statewide totals differ")
    w=load_workbook(a.parish,read_only=True,data_only=True);seen=set()
    for sheet in w:
        rows=list(sheet.values);check_date(rows)
        blocks=post_blocks(rows,r"PAR \d{2}")
        if len(blocks)!=1:raise ValueError("Missing/ambiguous parish control")
        label,block=next(iter(blocks.items()));code=label[-2:]
        if code in seen or code not in parishes or block!=parishes[code]:raise ValueError("Parish source mismatch "+code)
        seen.add(code)
    w.close()
    if seen!=set(parishes):raise ValueError("Incomplete parish source")
    names={x["code"]:x["name"] for x in json.loads((ROOT/"data/processed/v2_parish_transfers_2024_2026.json").read_text())["parishes"]}
    def record(b):return {"registered":b[0][0],"voted":b[1][0]}
    release={"schema":1,"election":"2026-12-12","status":"audited","reviewed":True,"audit_date":a.audit_date,"denominator_scope":a.denominator_scope,"sources":sources,"statewide":record(total),"parishes":[{"parish_code":k,"name":names[k],**record(v)} for k,v in sorted(parishes.items())]}
    a.output.write_text(json.dumps(release,indent=2)+"\n")
    print("Validated",len(parishes),"parish source records. Review output before committing.")
if __name__=="__main__":main()
