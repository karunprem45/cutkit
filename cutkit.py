"""CutKit: parametric finger-joint storage bins for a laser cutter.

Give the inside size of the bin you want, the sheet thickness and the laser's
kerf. CutKit draws the five panels (open top) with interlocking finger joints,
widens every outline by half the kerf so the parts fit after cutting, and lays
them out on one SVG sheet sized to the laser bed.

Red lines (#FF0000) are cuts. Blue text (#0000FF) is engraved part labels.
Check the color and line-weight rules of your own shop before you cut.
"""
import argparse
import math
import sys
from xml.sax.saxutils import escape

CUT = "#FF0000"
ENGRAVE = "#0000FF"
GAP = 4.0  # mm between parts on the sheet


def finger_count(length, target):
    """Odd number of segments so both ends of an edge match."""
    n = max(3, int(round(length / target)))
    if n % 2 == 0:
        n += 1
    return n


def edge_states(kind, n):
    """Per-segment recess: 0 = material reaches the edge, 1 = cut back by t.
    'T' starts and ends at the edge, 'S' is its exact complement, 'F' is flat."""
    if kind == "F":
        return [0] * n
    base = [i % 2 for i in range(n)]  # T: 0,1,0,1,...,0
    return base if kind == "T" else [1 - b for b in base]


def panel_outline(a, b, edges, t, target):
    """Outline of an a x b panel. edges = (bottom, right, top, left) kinds.
    Returns a closed counter-clockwise list of (x, y) points in mm."""
    lengths = [a, b, a, b]
    ns = [finger_count(L, target) for L in lengths]
    st = [edge_states(k, n) for k, n in zip(edges, ns)]

    def recess(e, end):  # recess of edge e at its start (0) or end (1)
        return st[e][0] if end == 0 else st[e][-1]

    # Corner points: bottom-left, bottom-right, top-right, top-left
    bl = (t * recess(3, 1), t * recess(0, 0))
    br = (a - t * recess(1, 0), t * recess(0, 1))
    tr = (a - t * recess(1, 1), b - t * recess(2, 0))
    tl = (t * recess(3, 0), b - t * recess(2, 1))

    pts = [bl]
    # bottom edge, x from 0 to a, y = recess*t
    s = a / ns[0]
    for k in range(1, ns[0]):
        x = k * s
        pts += [(x, t * st[0][k - 1]), (x, t * st[0][k])]
    pts.append(br)
    # right edge, y from 0 to b, x = a - recess*t
    s = b / ns[1]
    for k in range(1, ns[1]):
        y = k * s
        pts += [(a - t * st[1][k - 1], y), (a - t * st[1][k], y)]
    pts.append(tr)
    # top edge, x from a to 0, y = b - recess*t
    s = a / ns[2]
    for k in range(1, ns[2]):
        x = a - k * s
        pts += [(x, b - t * st[2][k - 1]), (x, b - t * st[2][k])]
    pts.append(tl)
    # left edge, y from b to 0, x = recess*t
    s = b / ns[3]
    for k in range(1, ns[3]):
        y = b - k * s
        pts += [(t * st[3][k - 1], y), (t * st[3][k], y)]
    return simplify(pts)


def simplify(pts):
    """Drop repeated and collinear points so every corner is a real turn."""
    out = []
    for p in pts:
        if not out or (abs(p[0] - out[-1][0]) > 1e-9 or abs(p[1] - out[-1][1]) > 1e-9):
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < 1e-9 and abs(out[0][1] - out[-1][1]) < 1e-9:
        out.pop()
    changed = True
    while changed and len(out) > 3:
        changed = False
        for i in range(len(out)):
            p0, p1, p2 = out[i - 1], out[i], out[(i + 1) % len(out)]
            cross = (p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])
            if abs(cross) < 1e-9:
                out.pop(i)
                changed = True
                break
    return out


def signed_area(pts):
    return 0.5 * sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))


def offset_rectilinear(pts, d):
    """Grow an axis-aligned polygon outward by d (half the kerf)."""
    if d == 0:
        return list(pts)
    if signed_area(pts) < 0:
        pts = pts[::-1]
    n = len(pts)
    out = []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        # outward normal of a CCW edge (dx, dy) is (dy, -dx)
        def normal(u, v):
            dx, dy = v[0] - u[0], v[1] - u[1]
            L = math.hypot(dx, dy)
            return (dy / L, -dx / L)
        n1, n2 = normal(p0, p1), normal(p1, p2)
        out.append((p1[0] + d * (n1[0] + n2[0]), p1[1] + d * (n1[1] + n2[1])))
    return out


def box_panels(w, d, h, t, target):
    """Open-top box from inside dimensions. Returns [(name, outline)]."""
    wo, do, ho = w + 2 * t, d + 2 * t, h + t
    return [
        ("bottom", panel_outline(wo, do, ("S", "S", "S", "S"), t, target)),
        ("front", panel_outline(wo, ho, ("T", "T", "F", "T"), t, target)),
        ("back", panel_outline(wo, ho, ("T", "T", "F", "T"), t, target)),
        ("left", panel_outline(do, ho, ("T", "S", "F", "S"), t, target)),
        ("right", panel_outline(do, ho, ("T", "S", "F", "S"), t, target)),
    ]


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def layout(parts, bed_w):
    """Shelf packing, left to right then next row. Returns placed parts and height used."""
    placed, x, y, row_h = [], GAP, GAP, 0.0
    for name, pts in parts:
        x0, y0, x1, y1 = bbox(pts)
        pw, ph = x1 - x0, y1 - y0
        if x + pw + GAP > bed_w and x > GAP:
            x, y, row_h = GAP, y + row_h + GAP, 0.0
        placed.append((name, [(px - x0 + x, py - y0 + y) for px, py in pts]))
        x += pw + GAP
        row_h = max(row_h, ph)
    return placed, y + row_h + GAP


def to_svg(placed, sheet_w, sheet_h, label):
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_w:.2f}mm" height="{sheet_h:.2f}mm" '
        f'viewBox="0 0 {sheet_w:.3f} {sheet_h:.3f}">'
    ]
    for name, pts in placed:
        # SVG y grows downward; flip inside the sheet so the drawing reads upright
        d = "M " + " L ".join(f"{x:.3f},{sheet_h - y:.3f}" for x, y in pts) + " Z"
        out.append(f'<path d="{d}" fill="none" stroke="{CUT}" stroke-width="0.01"/>')
        x0, y0, x1, y1 = bbox(pts)
        cx, cy = (x0 + x1) / 2, sheet_h - (y0 + y1) / 2
        text = f"{label} {name}" if label else name
        out.append(f'<text x="{cx:.2f}" y="{cy:.2f}" font-size="4" text-anchor="middle" '
                   f'fill="{ENGRAVE}" font-family="sans-serif">{escape(text)}</text>')
    out.append("</svg>")
    return "\n".join(out)


def validate(w, d, h, t, kerf, target):
    errors = []
    if min(w, d, h) <= 0:
        errors.append("inside width, depth and height must be positive")
    if t <= 0:
        errors.append("thickness must be positive")
    if not 0 <= kerf < t:
        errors.append("kerf must be zero or more and smaller than the thickness")
    if target < 2 * t:
        errors.append("finger width should be at least twice the thickness or the fingers snap")
    return errors


def build(w, d, h, t, kerf, target, bed_w, bed_h, label=""):
    errors = validate(w, d, h, t, kerf, target)
    if errors:
        raise ValueError("; ".join(errors))
    parts = [(n, offset_rectilinear(p, kerf / 2)) for n, p in box_panels(w, d, h, t, target)]
    placed, used_h = layout(parts, bed_w)
    widest = max(bbox(p)[2] for _, p in placed) + GAP
    if widest > bed_w or used_h > bed_h:
        raise ValueError(f"parts need {widest:.0f} x {used_h:.0f} mm but the bed is {bed_w:.0f} x {bed_h:.0f} mm")
    return to_svg(placed, bed_w, bed_h, label), placed


def main(argv=None):
    ap = argparse.ArgumentParser(description="Laser-cut finger-joint bin generator (all sizes in mm)")
    ap.add_argument("--width", type=float, required=True, help="inside width")
    ap.add_argument("--depth", type=float, required=True, help="inside depth")
    ap.add_argument("--height", type=float, required=True, help="inside height")
    ap.add_argument("--thickness", type=float, default=3.0, help="sheet thickness, measure it with calipers")
    ap.add_argument("--kerf", type=float, default=0.15, help="laser kerf, measure it with a test cut")
    ap.add_argument("--finger", type=float, default=12.0, help="target finger width")
    ap.add_argument("--bed", default="600x450", help="laser bed or sheet size, WxH")
    ap.add_argument("--label", default="", help="text engraved on each part, e.g. a tool name")
    ap.add_argument("-o", "--out", default="bin.svg")
    a = ap.parse_args(argv)
    try:
        bed_w, bed_h = (float(v) for v in a.bed.lower().split("x"))
    except ValueError:
        print(f"error: --bed must look like 600x450, got {a.bed!r}", file=sys.stderr)
        return 1
    try:
        svg, placed = build(a.width, a.depth, a.height, a.thickness, a.kerf, a.finger, bed_w, bed_h, a.label)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    try:
        with open(a.out, "w") as f:
            f.write(svg)
    except OSError as e:
        print(f"error: could not write {a.out}: {e.strerror}", file=sys.stderr)
        return 1
    print(f"wrote {a.out}: {len(placed)} parts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
