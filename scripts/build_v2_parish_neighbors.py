"""Build map-scale parish adjacency with Python standard library only.
The two existing topology-consistent parish/district display layers must agree.
Positive-length collinear segment overlap handles differing vertex segmentation;
point contacts and internal district boundaries within a parish are excluded.
"""
import argparse
from collections import defaultdict
from itertools import pairwise
from math import gcd
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
SOURCES=["data/processed/parish_districts_2024.geojson","data/processed/parish_districts_2026.geojson"]
OUTPUT=ROOT/"data/processed/v2_parish_neighbors.json"
METHOD="Positive-length collinear boundary segment overlap on the two preserved, topology-consistent generalized parish district layers, coordinates quantized to 0.00001 degree. Same-parish fragments ignored; point-only contacts excluded. Both plan layers must give identical neighbor pairs. This is a map-scale adjacency reference, not a legal boundary survey."
def edges(features):
    lines=defaultdict(list)
    out={}
    for f in features:
        p=f["properties"]["geoid"]
        out.setdefault(p,set())
        g=f["geometry"]
        if g["type"] not in ("Polygon","MultiPolygon"):raise ValueError("Unexpected geometry")
        polys=[g["coordinates"]] if g["type"]=="Polygon" else g["coordinates"]
        for poly in polys:
            for ring in poly:
                points=[tuple(round(v*100000) for v in pt) for pt in ring]
                if points[0]!=points[-1]:raise ValueError("Open ring")
                for (ax,ay),(bx,by) in pairwise(points):
                    dx,dy=bx-ax,by-ay
                    if dx==dy==0:continue
                    q=gcd(abs(dx),abs(dy));dx//=q;dy//=q
                    if dx<0 or (dx==0 and dy<0):dx,dy=-dx,-dy
                    t,u=ax*dx+ay*dy,bx*dx+by*dy
                    lines[dx,dy,dx*ay-dy*ax].append((min(t,u),max(t,u),p))
    for intervals in lines.values():
        intervals.sort()
        for i,(lo,hi,p) in enumerate(intervals):
            for j in range(i+1,len(intervals)):
                a,b,q=intervals[j]
                if a>=hi:break
                if p!=q and min(hi,b)>max(lo,a):out[p].add(q);out[q].add(p)
    return {k:sorted(v) for k,v in sorted(out.items())}
def build():
    a,b=[edges(json.loads((ROOT/p).read_text())["features"]) for p in SOURCES]
    assert a==b,"The two plan layers disagree on adjacency"
    assert len(a)==64 and all(a.values())
    assert all(k in a[n] for k,ns in a.items() for n in ns)
    d=json.loads((ROOT/"data/processed/parish_participation_2026-11-03_revised.json").read_text())
    codes={r["geoid"]:r["parish_code"] for r in d["parishes"]}
    assert set(a)==set(codes)
    neighbors={codes[k]:sorted(codes[n] for n in ns) for k,ns in a.items()}
    pairs=sum(map(len,neighbors.values()))//2
    assert pairs==161
    return {"schema":1,"method":METHOD,"sources":SOURCES,"parish_count":64,"pair_count":pairs,"neighbors":dict(sorted(neighbors.items()))}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");args=p.parse_args()
    d=build()
    if args.check:assert d==json.loads(OUTPUT.read_text()),"Committed adjacency differs from sources"
    else:OUTPUT.write_text(json.dumps(d,indent=2)+"\n")
    print("PASS: 64 parishes, 161 symmetric positive-length boundary pairs; both plan layers agree")
