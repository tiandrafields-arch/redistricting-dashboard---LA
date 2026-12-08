"""Prepare the ArcGIS web map definition and portable GeoPackage from the public layers."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
OUTPUT = ROOT / "assets" / "gis"
SITE = "https://tiandrafields-arch.github.io/redistricting-dashboard---LA/"
LAYERS = [
    ("participation", "december_parish_participation", "December 2026 early and absentee voting by parish"),
    ("districts2024", "parish_districts_2024", "2024 Act 2, SB 8 · Congressional districts by parish"),
    ("districts2026", "parish_districts_2026", "2026 Act 2, SB 121 · Congressional districts by parish"),
]
BOUNDING_BOXES = {
    "Louisiana": (-94.1, 28.8, -88.7, 33.1),
    "East Baton Rouge Parish": (-91.33, 30.29, -90.82, 30.75),
}
COUNT_FIELDS = {
    "total": "All early and absentee ballots", "in_person": "In person", "absentee": "Absentee",
    "democratic": "Democratic registration", "republican": "Republican registration",
    "no_party": "No party", "other_party": "Other parties",
    "white": "White", "black": "Black", "other_race": "Other race",
    "female": "Female", "male": "Male", "sex_unallocated": "Unclassified sex",
}


def extent(coords):
    return dict(zip(("xmin", "ymin", "xmax", "ymax"), coords), spatialReference={"wkid": 4326})


def fill(color, stroke, width=1):
    return {"type": "esriSFS", "style": "esriSFSSolid", "color": color,
            "outline": {"type": "esriSLS", "style": "esriSLSSolid", "color": stroke, "width": width}}


def layer_definition(key, file, title):
    historical = key == "districts2024"
    parish = key == "participation"
    fields = {"parish": "Parish"}
    if not parish:
        fields["district"] = "Congressional district"
    if not historical:
        fields["status" if parish else "participation_status"] = "Reporting status"
        fields.update(COUNT_FIELDS)
        fields["through" if parish else "reporting_period_end"] = "Activity through"
    fields = [{"fieldName": name, "label": label, "visible": True} for name, label in fields.items()]
    line = [17, 95, 100, 235] if historical else [47, 38, 62, 235]
    if parish:
        colors = [[237,246,245,245],[185,223,217,245],[121,191,182,245],[57,144,133,245],[16,98,91,245]]
        classes = [(499, "Under 500"), (1499, "500 to 1,499"), (4999, "1,500 to 4,999"),
                   (9999, "5,000 to 9,999"), (2147483647, "10,000 or more")]
        renderer = {"type": "classBreaks", "field": "total", "minValue": 0,
                    "defaultLabel": "No reported December election count",
                    "defaultSymbol": fill([255,255,255,255], [110,122,126,230], .5),
                    "classBreakInfos": [
                        {"classMaxValue": maximum, "label": label, "symbol": fill(color, [95,111,116,255], .5)}
                        for (maximum,label),color in zip(classes,colors)]}
    else:
        renderer = {"type": "simple", "symbol": fill([255,255,255,0], line, 1.4)}
    return {"id": key, "title": title, "layerType": "GeoJSON",
            "url": SITE + "data/processed/" + file + ".geojson", "visibility": not historical,
            "opacity": 1, "layerDefinition": {"drawingInfo": {"renderer": renderer}},
            "popupInfo": {"title": "{parish}" if parish else "{parish} · District {district}",
                          "fieldInfos": fields, "popupElements": [{"type":"fields","fieldInfos":fields}]}}


def build(report):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    document = {
        "version": "2.30", "authoringApp": "Civic Lens Data", "authoringAppVersion": "1.0",
        "spatialReference": {"wkid": 102100, "latestWkid": 3857},
        "baseMap": {"title": "Light gray canvas", "baseMapLayers": [{
            "id": "grayCanvas", "layerType": "ArcGISTiledMapServiceLayer", "visibility": True,
            "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer"}]},
        "initialState": {"viewpoint":{"targetGeometry":extent(BOUNDING_BOXES["Louisiana"])}},
        "bookmarks": [{"name": name,"extent":extent(coords)} for name,coords in BOUNDING_BOXES.items()],
        "operationalLayers": [layer_definition(*entry) for entry in LAYERS],
    }
    # Fix GeoPackage and zip timestamps so unchanged inputs produce unchanged downloads.
    publication = report["report_printed_at"][:10]
    with tempfile.TemporaryDirectory() as stage:
        db = Path(stage) / "civic-lens-louisiana.gpkg"
        for i, (key, file, title) in enumerate(LAYERS):
            cmd = ["ogr2ogr", "-f", "GPKG"]
            if i:
                cmd.append("-update")
            cmd.extend([str(db), str(DATA / (file + ".geojson")), "-nln", key,
                        "-nlt", "MULTIPOLYGON", "-lco", "IDENTIFIER=" + title])
            subprocess.run(cmd, check=True, env={**os.environ, "OGR_CURRENT_DATE": publication+"T00:00:00.000Z"})
        with ZipFile(OUTPUT / "civic-lens-louisiana.gpkg.zip", "w", compression=ZIP_DEFLATED) as archive:
            info = ZipInfo(db.name, (*map(int, publication.split("-")), 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, db.read_bytes())
    (OUTPUT / "civic-lens.webmap.json").write_text(json.dumps(document, indent=2) + "\n")


if __name__ == "__main__":
    build(json.loads((DATA / "early_voting_2026-12-12.json").read_text()))
