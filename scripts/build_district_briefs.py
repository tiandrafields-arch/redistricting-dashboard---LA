"""Build the two December House briefs from the dashboard's verified snapshots.

Run after the boundary build with Python, ReportLab, Pillow and fontTools.
"""
from datetime import date
from io import BytesIO
import json
from math import cos, radians
from pathlib import Path
from tempfile import TemporaryDirectory

from fontTools.ttLib import TTFont as OpenTypeFont
from PIL import Image
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from collect_runoff_results import RACES
from render_runoff_early_voting import DEMOGRAPHICS, full_date

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
DASHBOARD = "https://tiandrafields-arch.github.io/redistricting-dashboard---LA/"
PLAN = "https://redist.legis.la.gov/2026_Files/2026CONGRESSACT2"
SAMPLE = "https://voterportal.sos.la.gov/sampleballot"
INK, MUTED, TEAL, RULE = "#101b22", "#435965", "#006873", "#c1cdd0"
PORTRAIT = {"63": "gabe-firment", "66": "pat-moore", "60": "chauna-banks", "67": "blake-miguez"}
MAP_LABELS = {5: ["Ouachita", "Rapides", "Washington"], 6: ["East Baton Rouge", "Livingston", "Lafourche"]}
HEIGHT = letter[1]


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8"))


def text(c, x, y, value, size=10, font="Helvetica", color=INK, align="left"):
    c.setFillColor(HexColor(color))
    c.setFont(font, size)
    method = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align]
    method(x, HEIGHT - y, value)


def line(c, x1, x2, y, color=RULE, width=.65):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.line(x1, HEIGHT - y, x2, HEIGHT - y)


def wrap(c, x, y, value, width, size=10, leading=14, color=MUTED):
    for segment in simpleSplit(value, "Helvetica", size, width):
        text(c, x, y, segment, size, color=color)
        y += leading
    return y


def link(c, x, y, label, url, size=9):
    width = pdfmetrics.stringWidth(label, "Helvetica", size)
    text(c, x, y, label, size, color=TEAL)
    line(c, x, x + width, y + 1.5, TEAL, .45)
    c.linkURL(url, (x, HEIGHT - y - 3, x + width, HEIGHT - y + size), relative=0)
    return x + width


def polygons(feature):
    geometry = feature["geometry"]
    return [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]


def map_pin(feature):
    """Choose an interior point with the greatest clearance on a horizontal scanline."""
    best = None
    for polygon in polygons(feature):
        ys = [p[1] for p in polygon[0]]
        low, high = min(ys), max(ys)
        for i in range(1, 20):
            y = low + (high - low) * i / 20
            crossings = []
            for ring in polygon:
                for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
                    if (y1 <= y < y2) or (y2 <= y < y1):
                        crossings.append(x1 + (x2 - x1) * (y - y1) / (y2 - y1))
            crossings.sort()
            for left, right in zip(crossings[::2], crossings[1::2]):
                score = right - left
                if best is None or score > best[0]:
                    best = (score, (left + right) / 2, y)
    if best is None:
        raise ValueError("No interior point for map label")
    return best[1:]


def draw_map(c, district, pieces, parishes):
    areas = [f for f in pieces if int(f["properties"]["district"]) == district]
    coordinates = [point for f in areas for poly in polygons(f) for point in poly[0]]
    xs, ys = zip(*coordinates)
    lon = (min(xs) + max(xs)) / 2
    lat = (min(ys) + max(ys)) / 2
    ratio = cos(radians(lat))
    x, top, width, height = 33, 151, 256, 178
    scale = min(width * .88 / ((max(xs) - min(xs)) * ratio), height * .88 / (max(ys) - min(ys)))

    def screen(px, py):
        return x + width / 2 + (px - lon) * ratio * scale, HEIGHT - top - height / 2 + (py - lat) * scale

    c.saveState()
    mask = c.beginPath()
    mask.rect(x, HEIGHT - top - height, width, height)
    c.clipPath(mask, stroke=0)
    c.setFillColor(HexColor("#f4f7f7"))
    c.rect(x, HEIGHT - top - height, width, height, stroke=0, fill=1)
    for features, fill, edge, stroke in [
        (parishes, "#e2e9e9", "#adbabe", .35), (areas, "#87c2bd", "#286a6f", .58)
    ]:
        for feature in features:
            path = c.beginPath()
            for poly in polygons(feature):
                for ring in poly:
                    path.moveTo(*screen(*ring[0]))
                    for point in ring[1:]:
                        path.lineTo(*screen(*point))
                    path.close()
            c.setFillColor(HexColor(fill))
            c.setStrokeColor(HexColor(edge))
            c.setLineWidth(stroke)
            c.drawPath(path, stroke=1, fill=1, fillMode=0)
    names = MAP_LABELS[district]
    for n, name in enumerate(names, 1):
        matching = next(f for f in areas if f["properties"]["parish"].removesuffix(" Parish") == name)
        sx, sy = screen(*map_pin(matching))
        c.setFillColor(HexColor(INK))
        c.setStrokeColor(HexColor("#ffffff"))
        c.setLineWidth(.8)
        c.circle(sx, sy, 6.4, stroke=1, fill=1)
        text(c, sx, HEIGHT - sy + 2.6, str(n), 7.6, "Helvetica-Bold", "#ffffff", "center")
    c.restoreState()
    c.setFillColor(HexColor("#87c2bd"))
    c.setStrokeColor(HexColor("#286a6f"))
    c.rect(x, HEIGHT - 345, 8, 8, stroke=1, fill=1)
    text(c, x + 13, 345, f"District {district}   ·   Lines show parish boundaries", 8.5, color=MUTED)
    text(c, x, 360, "     ".join(f"{i}  {name}" for i, name in enumerate(names, 1)), 8.5)
    link(c, x, 375, "Louisiana Legislature  ·  Act 2 (SB 121), 2026", PLAN, 8.3)


def portrait(c, slug, x, y, size=42):
    with Image.open(ROOT / "assets" / "candidates" / f"{slug}.webp") as im:
        image = BytesIO()
        im.convert("RGB").save(image, "JPEG", quality=88)
        image.seek(0)
        c.saveState()
        shape = c.beginPath()
        shape.circle(x + size / 2, HEIGHT - y - size / 2, size / 2)
        c.clipPath(shape, stroke=0)
        c.drawImage(ImageReader(image), x, HEIGHT - y - size, size, size)
        c.restoreState()


def generate(district, report, coverage, portions, pieces, parishes, output):
    row = next(r for r in report["districts"] if int(r["district"]) == district)
    included = [r for r in coverage["parishes"].values() if district in r["runoff_districts"]]
    split = sorted(r["name"] for r in included if len(r["congressional_districts"]) > 1)
    names = ", ".join(split[:-1]) + (" and " if len(split) > 1 else "") + split[-1]
    through = full_date(date.fromisoformat(report["reporting_period_end"]))
    published = full_date(date.fromisoformat(report["detail_report_printed_at"][:10]))
    election = full_date(date.fromisoformat(report["election_date"]))
    address = DASHBOARD + f"#house-district-{district}"
    c = Canvas(str(output), pagesize=letter, pageCompression=1, invariant=1, lang="en-US")
    c.setTitle(f"Louisiana Congressional District {district} · December runoff brief")
    c.setAuthor("Tia Fields · Civic Lens Data · Provisional Consulting LLC")
    text(c, 33, 40, "Civic Lens Data", 19, "Helvetica-Bold", TEAL)
    text(c, 579, 39, "Provisional Consulting LLC", 10, "Helvetica-Bold", align="right")
    line(c, 33, 579, 50, INK, 1)
    text(c, 33, 87, f"Congressional District {district}", 34, "NotoDisplay")
    text(c, 34, 107, f"Louisiana  ·  U.S. House runoff  ·  {election}", 11.3, color=MUTED)
    line(c, 33, 579, 118)
    text(c, 33, 142, "District boundaries", 16, "NotoDisplay")
    draw_map(c, district, pieces, parishes)
    text(c, 313, 142, "Early and absentee ballots", 16, "NotoDisplay")
    text(c, 313, 181, f"{row['total']:,}", 35, "Helvetica-Bold")
    text(c, 313, 199, f"Through {through}", 10.1, color=MUTED)
    for x, field, label in [(313, "in_person", "In person"), (449, "absentee", "Absentee")]:
        text(c, x, 224, f"{row[field]:,}", 15, "Helvetica-Bold")
        text(c, x, 239, label, 10, color=MUTED)
    line(c, 313, 579, 250)
    text(c, 313, 269, f"{len(included)} parishes in this district", 11, "Helvetica-Bold", TEAL)
    next_y = wrap(c, 313, 286, f"Only parts of {names} are in District {district}.", 266)
    code = {5: "53", 6: "17"}[district]
    local = next(p for p in report["parishes"] if p["parish_code"] == code)
    portion = portions["parishes"][code][str(district)]["total"]
    example = (f'{local["parish"]} recorded {local["total"]:,} early and absentee ballots. '
               f'{portion:,} came from its District {district} portion.')
    wrap(c, 313, next_y + 5, example, 266)
    link(c, 313, 375, "Check your official sample ballot", SAMPLE, 9)
    line(c, 33, 579, 389, INK, 1)
    text(c, 33, 415, "Candidates on the ballot", 19, "NotoDisplay")
    for x, (candidate, ballot) in zip((33, 313), RACES[str(district)][1].values()):
        name, code = candidate.rsplit(" (", 1)
        if name.count('"') == 2:
            name = name.replace('"', "“", 1).replace('"', "”", 1)
        party = {"DEM)": "Democrat", "REP)": "Republican"}[code]
        portrait(c, PORTRAIT[ballot], x, 428)
        text(c, x + 52, 446, name, 12, "Helvetica-Bold")
        text(c, x + 52, 463, f"{party}   ·   Ballot {ballot}", 10.2, color=MUTED)
    line(c, 33, 579, 487, INK, 1)
    text(c, 33, 513, "Who voted early in this district?", 19, "NotoDisplay")
    text(c, 33, 530, "Shares use all reported early and absentee ballots cast by district residents across all contests.", 9.6, color=MUTED)
    for i, (heading, fields) in enumerate(DEMOGRAPHICS):
        x = 33 + 185 * i
        text(c, x, 553, heading, 10.5, "Helvetica-Bold")
        text(c, x, 567, "Category", 8.2, color=MUTED)
        text(c, x + 119, 567, "Ballots", 8.2, color=MUTED, align="right")
        text(c, x + 174, 567, "Share", 8.2, color=MUTED, align="right")
        line(c, x, x + 174, 572)
        for j, (field, category) in enumerate(fields):
            y = 587 + 15 * j
            text(c, x, y, category, 9.9)
            text(c, x + 119, y, f"{row[field]:,}", 9.9, align="right")
            text(c, x + 174, y, f"{100 * row[field] / row['total']:.2f}%", 9.9, color=TEAL, align="right")
        if sum(row[field] for field, _ in fields) != row["total"]:
            raise ValueError(f"District {district}: {heading} does not reconcile")
    text(c, 33, 651, "Party reflects voter registration. Unclassified is the difference between the total and the two published sex counts.", 9, color=MUTED)
    line(c, 33, 579, 669, INK, 1)
    text(c, 33, 691, f"Louisiana Secretary of State  ·  Report published {published}", 10, "Helvetica-Bold")
    link(c, 33, 711, "Early voting by district and parish", report["detail_source_url"])
    link(c, 198, 711, "Official candidate roster", coverage["sources"]["december_runoffs"]["race_list"]["url"])
    link(c, 33, 737, "Open the Civic Lens district dashboard", address, 10.2)
    text(c, 33, 754, DASHBOARD.removeprefix("https://"), 8.2, color=MUTED)
    text(c, 33, 769, "Analysis by Tia Fields  ·  Civic Lens Data, a product of Provisional Consulting LLC", 8.2, color=MUTED)
    qr = Drawing(62, 62)
    qr.add(QrCodeWidget(address, barWidth=62, barHeight=62, barBorder=4))
    renderPDF.draw(qr, c, 518, HEIGHT - 752)
    c.linkURL(address, (518, HEIGHT - 752, 580, HEIGHT - 690), relative=0)
    text(c, 549, 765, "Scan for district", 7.5, color=MUTED, align="center")
    c.showPage()
    c.save()


def main():
    report = json_file(DATA / "early_voting_2026-12-12.json")
    coverage = json_file(DATA / "runoff_coverage_2026-12-12.json")
    portions = json_file(DATA / "early_voting_parish_districts_2026-12-12.json")
    if portions["reporting_period_end"] != report["reporting_period_end"]:
        raise ValueError("Parish portions and district totals must cover the same reporting period")
    pieces = json_file(DATA / "parish_districts_2026.geojson")["features"]
    parishes = json_file(ROOT / "data" / "louisiana_parishes_2026.geojson")["features"]
    font = OpenTypeFont(ROOT / "assets/fonts/noto-serif-display-latin.woff", recalcTimestamp=False)
    font.flavor = None
    ttf = BytesIO()
    font.save(ttf)
    ttf.seek(0)
    pdfmetrics.registerFont(TTFont("NotoDisplay", ttf))
    folder = ROOT / "assets" / "briefs"
    folder.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        for district in (5, 6):
            path = Path(tmp) / f"congressional-district-{district}.pdf"
            generate(district, report, coverage, portions, pieces, parishes, path)
        for path in Path(tmp).glob("*.pdf"):
            path.replace(folder / path.name)


if __name__ == "__main__":
    main()
