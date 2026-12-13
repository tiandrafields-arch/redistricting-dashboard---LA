"""Audit the Numbers VTD assignment against both displayed plans, and review current
precinct geometry when authoritative files can be retrieved. This is a spatial check,
not a same-vintage voter reallocation or certified precinct crosswalk.
"""
from pathlib import Path
from collections import Counter, defaultdict
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile
import csv, hashlib, json, re
import shapefile
from numbers_parser import Document
from pyproj import Transformer
from shapely import make_valid, union_all
from shapely.geometry import shape
from shapely.ops import transform
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data/processed"
MAN=json.loads((ROOT/"data/sources/congressional_plans/source_manifest.json").read_text())
BOOK=ROOT/"Data/Registration/SB121_VTD_assignment.numbers"
project=Transformer.from_crs(4326,5070,always_xy=True).transform
def geom(g):
    q=shape(g)
    if not q.is_valid:q=make_valid(q)
    return transform(project,q)
def plan_web(year):
    f=json.loads((OUT/f"parish_districts_{year}.geojson").read_text())["features"]
    groups=defaultdict(list)
    for x in f:groups[int(x["properties"]["district"])].append(geom(x["geometry"]))
    return {k:union_all(v) for k,v in groups.items()}
plans={y:plan_web(y) for y in (2024,2026)}
def classification(g,plan):
    if g.is_empty or g.area<=0:return [],"unresolved"
    a=sorted([(k,g.intersection(v).area/g.area) for k,v in plan.items() if g.intersects(v)],key=lambda x:-x[1])
    if not a or abs(sum(x[1] for x in a)-1)>0.002:return [],"unresolved"
    material=[k for k,v in a if v>=0.001]
    if a[0][1]>=0.999 and len(material)==1:return material,"whole"
    return sorted(material),"split_or_edge"
def read_shapes(reader):
    records={}
    for sr in reader.iterShapeRecords():
        v=sr.record.as_dict();upper={k.upper():x for k,x in v.items()}
        identifier=upper.get("GEOID20") or upper.get("GEOID")
        if identifier is None:raise ValueError("No GEOID field in precinct shape")
        k=str(identifier).strip()
        if not k or k in records:raise ValueError("Missing/duplicate shape GEOID "+k)
        records[k]=(v,geom(sr.shape.__geo_interface__))
    return records
vtd_path=ROOT/MAN["parish_mask"]["file"]
for ext in ("shp","shx","dbf","prj"):
    path=vtd_path.with_suffix("."+ext)
    assert hashlib.sha256(path.read_bytes()).hexdigest()==MAN["parish_mask"][ext+"_sha256"]
vtd=read_shapes(shapefile.Reader(str(vtd_path)))
def key(v):
    return str(v).strip().removesuffix(".0") if v is not None else ""
records={}
for sheet in Document(str(BOOK)).sheets:
    for table in sheet.tables:
        rows=table.rows(values_only=True)
        header=None
        for row in rows:
            names=[str(x).strip().lower() if x is not None else "" for x in row]
            if "geoid20" in names and "district" in names:
                header=(names.index("geoid20"),names.index("district"));continue
            if header is None:continue
            k=key(row[header[0]]) if len(row)>header[0] else ""
            if not re.fullmatch(r"22[0-9A-Za-z-]{8,12}",k):continue
            value=key(row[header[1]]) if len(row)>header[1] else ""
            m=re.fullmatch(r"(?:District\s*)?([1-6])",value,re.I)
            assignment=int(m[1]) if m else None
            if k in records:raise ValueError("Duplicate Numbers GEOID "+k)
            records[k]=assignment
if not records:raise ValueError("No Numbers VTD rows decoded")
counts=Counter(workbook_rows=len(records));rows=[];parish_summary=defaultdict(Counter)
for k,d in sorted(records.items()):
    p=k[:5]; row={"vtd_geoid":k,"parish_geoid":p,"numbers_district":d,"districts_2024":"","districts_2026":"","old_class":"","new_class":"","review_status":"","whole_area_change":""}
    if k not in vtd:
        status="unmatched"
    else:
        counts["matched"]+=1
        a,ac=classification(vtd[k][1],plans[2024]);b,bc=classification(vtd[k][1],plans[2026])
        row.update(districts_2024=";".join(map(str,a)),districts_2026=";".join(map(str,b)),old_class=ac,new_class=bc)
        if d is None or ac!="whole" or bc!="whole":status="uncertain"
        elif b!=[d]:status="disagree"
        else:
            status="agree"
            if a!=b:row["whole_area_change"]=f"{a[0]}>{b[0]}";counts["whole_area_changes"]+=1
    row["review_status"]=status;counts[status]+=1;parish_summary[p][status]+=1
    if row["whole_area_change"]:parish_summary[p]["whole_area_changes"]+=1
    rows.append(row)
counts["uncertain"]+=counts["unmatched"]
def write_csv(name,rows):
    with (OUT/name).open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write_csv("v2_vtd_validation.csv",rows)
def get(url,expected=None):
    with urlopen(Request(url,headers={"User-Agent":"Civic Lens Data"}),timeout=60) as r:b=r.read()
    h=hashlib.sha256(b).hexdigest()
    if expected and h!=expected:raise ValueError("Source hash changed")
    return b,h
def shapes_zip(b,root):
    from io import BytesIO
    with ZipFile(BytesIO(b)) as z:
        candidates=[n for n in z.namelist() if n.lower().endswith(".shp") and not n.startswith("__MACOSX/")]
        if len(candidates)!=1:raise ValueError("Expected one shapefile in official archive")
        n=candidates[0];stem=n[:-4]
        return shapefile.Reader(shp=BytesIO(z.read(n)),shx=BytesIO(z.read(stem+".shx")),dbf=BytesIO(z.read(stem+".dbf")))
def district_shapes(reader):
    d={int(r.record.as_dict()["DISTRICT_I"]):geom(r.shape.__geo_interface__) for r in reader.iterShapeRecords()}
    assert set(d)==set(range(1,7))
    return d
current_url="https://redist.legis.la.gov/2026_Files/Shapefiles/2026%20Precinct%20Shapefiles%20%2801-27-2026%29.zip"
status="not_verified";current_meta={}
try:
    raw,h=get(current_url);oldsrc=MAN["plans"]["2024"]["district_shapes"];oldraw,oh=get(oldsrc["url"],oldsrc["sha256"])
    newpath=ROOT/"la_cong_adopted_2026/SB_121_Enrolled/SB_121_Enrolled.shp"
    legal={2024:district_shapes(shapes_zip(oldraw,None)),2026:district_shapes(shapefile.Reader(str(newpath)))}
    cur=read_shapes(shapes_zip(raw,None))
    if not 3000<=len(cur)<=5000:raise ValueError("Unexpected current precinct coverage")
    pr=[];changes=Counter()
    for k,(attrs,g) in sorted(cur.items()):
        a,ac=classification(g,legal[2024]);b,bc=classification(g,legal[2026])
        change=f"{a[0]}>{b[0]}" if ac==bc=="whole" and a!=b else ""
        if change:changes[k[:5]]+=1
        pr.append({"precinct_geoid":k,"parish_geoid":k[:5],"precinct_name":str(attrs.get("NAME20",attrs.get("NAME",""))),"old_districts":";".join(map(str,a)),"new_districts":";".join(map(str,b)),"old_geometry_class":ac,"new_geometry_class":bc,"whole_area_change":change})
    write_csv("v2_current_precinct_review.csv",pr)
    status="verified_geometry_screen"
    current_meta={"source":current_url,"sha256":h,"prior_plan_sha256":oh,"precinct_rows":len(pr),"whole_geometry_changes":sum(changes.values()),"by_parish":dict(changes),"caution":"2026 precinct geometry compared on both plans, not an official election precinct assignment certification. Edge and split units are not classified as whole transfers."}
except Exception as e:
    current_meta={"source":current_url,"error":str(e)}
    print("CURRENT PRECINCT REVIEW NOT VERIFIED:",str(e))
result={"schema":1,"method":"Historical census VTD IDs joined to the preserved 2021 validated VTD shapefile. Equal area intersections against both generalized parish district layers: whole only when coverage reconciles within 0.2% and one district covers at least 99.9%. This is a geometry screen, not a legal precinct crosswalk. Split, edge, unmatched and discordant rows are retained; no voter count is allocated.","counts":dict(counts),"parish_summary":[{"geoid":p,**dict(v)} for p,v in sorted(parish_summary.items())],"numbers_source":str(BOOK.relative_to(ROOT)),"current_precinct_status":status,"current_precinct_review":current_meta}
(OUT/"v2_vtd_validation.json").write_text(json.dumps(result,indent=2)+"\n")
print("VTD VALIDATION SUMMARY",json.dumps(result,separators=(",",":")))
