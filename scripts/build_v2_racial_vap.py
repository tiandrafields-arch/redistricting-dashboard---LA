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
    print(json.dumps(report,indent=2))
    (OUT/"v2-racial-vap-review.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
