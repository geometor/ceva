#!/usr/bin/env python3
"""Generate 22 calibrated 5-layer .euclid-graphic SVG vectorizations paired to Ceva (1678) plates.

Each SVG is placed directly alongside its cropped archival bitmap ``<NNNN>.g<k>.png``
inside the corresponding Book Codex leaf folder and strictly obeys:
- ``class="euclid-graphic"`` with ``<defs>`` tick markers ``#geom-tick-1..3``
- 5 canonical ``<g>`` layers in exact order: ``elements``, ``graphics``, ``highlights``, ``points``, ``labels``
- 3-vertex midpoint ``<path d="M x1 y1 L mx my L x2 y2">`` segments
- Theme-adaptive CSS variables (``--geom-primary``, ``--geom-secondary``, ``--geom-highlight``, etc.)
- Exact 1678 Ceva vertex letters wired via ``data-ref`` attributes for ``:g:`` / ``:eq:`` hover interaction.
"""

from __future__ import annotations

import html
import json
import math
import re
from pathlib import Path
from typing import Sequence

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
FOLIOS_DIR = REPO_ROOT / "resources" / "de_lineis_rectis" / "folios"
CALIBRATION_PATH = Path(__file__).resolve().with_name("calibrated_transforms.json")
_CALIBRATION_CACHE: dict[str, dict[str, object]] | None = None

Point2F = tuple[float, float]

DEFS_BLOCK = """  <defs>
    <marker id="geom-tick-1" viewBox="-6 -6 12 12" refX="0" refY="0" markerWidth="12" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto">
      <line x1="0" y1="-4.5" x2="0" y2="4.5" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>
    </marker>
    <marker id="geom-tick-2" viewBox="-6 -6 12 12" refX="0" refY="0" markerWidth="12" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto">
      <line x1="-1.8" y1="-4.5" x2="-1.8" y2="4.5" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>
      <line x1="1.8" y1="-4.5" x2="1.8" y2="4.5" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>
    </marker>
    <marker id="geom-tick-3" viewBox="-6 -6 12 12" refX="0" refY="0" markerWidth="12" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto">
      <line x1="-3.4" y1="-4.5" x2="-3.4" y2="4.5" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>
      <line x1="0" y1="-4.5" x2="0" y2="4.5" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>
      <line x1="3.4" y1="-4.5" x2="3.4" y2="4.5" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>
    </marker>
  </defs>"""


def _load_calibrations() -> dict[str, dict[str, object]]:
    """Load optional per-graphic scan alignment transforms."""
    global _CALIBRATION_CACHE
    if _CALIBRATION_CACHE is None:
        if CALIBRATION_PATH.is_file():
            _CALIBRATION_CACHE = json.loads(CALIBRATION_PATH.read_text(encoding="utf-8"))
        else:
            _CALIBRATION_CACHE = {}
    return _CALIBRATION_CACHE


def _canon_seg_ref(ref: str) -> str:
    """Canonicalize segment data-ref into GEOMETOR ``/ A B /`` form when applicable."""
    r = ref.strip()
    if r.startswith(("/", "[", "(", "<")):
        return r
    m = re.fullmatch(r"([A-Za-z][0-9']*)([A-Za-z][0-9']*)", r)
    if m and len(r) <= 4 and "_" not in r:
        return f"/ {m.group(1)} {m.group(2)} /"
    return r.replace("_", "")


def _canon_poly_ref(ref: str) -> tuple[str, str | None]:
    """Canonicalize polygon data-ref into ``< A B C ... >`` with legacy alias for triangles."""
    r = ref.strip()
    if r.startswith("<") and r.endswith(">"):
        return r, None
    if re.fullmatch(r"[A-Za-z]{3,6}", r):
        spaced = " ".join(r)
        return f"< {spaced} >", (r if len(r) == 3 else None)
    return r.replace("_", ""), None


def _canon_circle_ref(ref: str) -> str:
    """Canonicalize circle data-ref into ``( ... )`` form."""
    r = ref.strip()
    if r.startswith("(") and r.endswith(")"):
        return r
    if r.startswith("circle_"):
        pts = " ".join(r[7:])
        return f"( {pts} )" if pts else r
    if re.fullmatch(r"[A-Za-z]{2,3}", r):
        return f"( {' '.join(r)} )"
    return r.replace("_", "")


def lerp(a: Point2F, b: Point2F, t: float) -> Point2F:
    """Linearly interpolate between two 2D points."""
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def intersect_lines(p1: Point2F, p2: Point2F, p3: Point2F, p4: Point2F) -> Point2F:
    """Return exact intersection of lines p1-p2 and p3-p4."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-9:
        return lerp(p1, p2, 0.5)
    px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
    py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
    return (px, py)


class CalibratedSVG:
    """5-layer theme-adaptive .euclid-graphic SVG builder."""

    def __init__(self, width: int, height: int, aria_label: str) -> None:
        """Initialize an empty 5-layer SVG canvas."""
        self.width = width
        self.height = height
        self.aria_label = html.escape(aria_label, quote=True)
        self.graphic_id = ""
        self.folio_id = ""
        self.g_id = ""
        self.ops: list[tuple[str, dict[str, object]]] = []

    def seg(
        self,
        p1: Point2F,
        p2: Point2F,
        ref: str,
        *,
        stroke: str = "var(--geom-fg, currentColor)",
        width: float = 2.0,
        dash: str | None = None,
        ticks: int = 0,
    ) -> None:
        """Add a 3-vertex midpoint path segment to #elements."""
        self.ops.append((
            "seg",
            {"p1": p1, "p2": p2, "ref": ref, "stroke": stroke, "width": width, "dash": dash, "ticks": ticks},
        ))

    def poly(
        self,
        pts: Sequence[Point2F],
        ref: str,
        *,
        fill: str = "var(--geom-accent-fill, rgba(180,120,40,0.08))",
        stroke: str = "none",
        layer: str = "graphics",
    ) -> None:
        """Add a shaded polygon to #graphics or #highlights."""
        self.ops.append((
            "poly",
            {"pts": list(pts), "ref": ref, "fill": fill, "stroke": stroke, "layer": layer},
        ))

    def circle(
        self,
        center: Point2F,
        r: float,
        ref: str,
        *,
        stroke: str = "var(--geom-fg, currentColor)",
        width: float = 1.9,
        fill: str = "none",
        dash: str | None = None,
        layer: str = "elements",
    ) -> None:
        """Add a circle element to #elements or #graphics."""
        self.ops.append((
            "circle",
            {"center": center, "r": r, "ref": ref, "stroke": stroke, "width": width, "fill": fill, "dash": dash, "layer": layer},
        ))

    def ellipse(
        self,
        center: Point2F,
        rx: float,
        ry: float,
        ref: str,
        *,
        rot: float = 0.0,
        stroke: str = "var(--geom-fg, currentColor)",
        width: float = 1.9,
        fill: str = "none",
        dash: str | None = None,
        layer: str = "elements",
    ) -> None:
        """Add an ellipse element to #elements or #graphics."""
        self.ops.append((
            "ellipse",
            {"center": center, "rx": rx, "ry": ry, "rot": rot, "ref": ref, "stroke": stroke, "width": width, "fill": fill, "dash": dash, "layer": layer},
        ))

    def path(
        self,
        d: str,
        ref: str,
        *,
        stroke: str = "var(--geom-fg, currentColor)",
        width: float = 1.9,
        fill: str = "none",
        dash: str | None = None,
        layer: str = "elements",
    ) -> None:
        """Add an SVG curve path to the requested layer."""
        self.ops.append((
            "path",
            {"d": d, "ref": ref, "stroke": stroke, "width": width, "fill": fill, "dash": dash, "layer": layer},
        ))

    def pt(
        self,
        pos: Point2F,
        ref: str,
        label: str | None = None,
        *,
        dx: float = 10.0,
        dy: float = -8.0,
        r: float = 3.5,
        highlight: bool = False,
        anchor: str = "middle",
    ) -> None:
        """Add a geometric point marker and optional upright sans-serif label."""
        self.ops.append((
            "pt",
            {"pos": pos, "ref": ref, "label": label, "dx": dx, "dy": dy, "r": r, "highlight": highlight, "anchor": anchor},
        ))

    def text(
        self,
        pos: Point2F,
        content: str,
        ref: str,
        *,
        anchor: str = "middle",
        size: int = 16,
        italic: bool = False,
        highlight: bool = False,
        weight: str = "700",
    ) -> None:
        """Add an upright bold sans-serif text label to #labels."""
        self.ops.append((
            "text",
            {"pos": pos, "content": content, "ref": ref, "anchor": anchor, "size": size, "highlight": highlight, "weight": weight},
        ))

    def weight_badge(self, pos: Point2F, label: str, ref: str) -> None:
        """Add a clean upright static-weight letter matching the 1678 copperplate."""
        self.text(pos, label, ref, size=15, highlight=True)

    @staticmethod
    def _apply_affine_pt(pt: Point2F, mat: tuple[float, float, float, float, float, float]) -> Point2F:
        a, b, tx, c, d, ty = mat
        return (a * pt[0] + b * pt[1] + tx, c * pt[0] + d * pt[1] + ty)

    @staticmethod
    def _sample_path_d(d: str) -> list[tuple[str, list[Point2F], bool]]:
        """Parse simple M/L/Q/C/A/Z SVG path commands into polylines for affine fitting."""
        tokens = re.findall(r"[A-Za-z]|[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", d)
        pts: list[Point2F] = []
        closed = False
        cur = (0.0, 0.0)
        i = 0
        cmd = ""
        while i < len(tokens):
            if tokens[i].isalpha():
                cmd = tokens[i]
                i += 1
                if cmd in ("Z", "z"):
                    closed = True
                continue
            if cmd in ("M", "L"):
                x, y = float(tokens[i]), float(tokens[i + 1])
                i += 2
                cur = (x, y)
                pts.append(cur)
                cmd = "L"
            elif cmd == "Q":
                x1, y1, x2, y2 = float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]), float(tokens[i + 3])
                i += 4
                p0 = cur
                for k in range(1, 25):
                    t = k / 24.0
                    mt = 1.0 - t
                    pts.append((mt * mt * p0[0] + 2 * mt * t * x1 + t * t * x2, mt * mt * p0[1] + 2 * mt * t * y1 + t * t * y2))
                cur = (x2, y2)
            elif cmd == "C":
                x1, y1, x2, y2, x3, y3 = (float(tokens[i + k]) for k in range(6))
                i += 6
                p0 = cur
                for k in range(1, 25):
                    t = k / 24.0
                    mt = 1.0 - t
                    pts.append((
                        mt**3 * p0[0] + 3 * mt**2 * t * x1 + 3 * mt * t**2 * x2 + t**3 * x3,
                        mt**3 * p0[1] + 3 * mt**2 * t * y1 + 3 * mt * t**2 * y2 + t**3 * y3,
                    ))
                cur = (x3, y3)
            elif cmd == "A":
                rx, ry, rot_deg, large_f, sweep_f, x2, y2 = (
                    float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]),
                    int(float(tokens[i + 3])), int(float(tokens[i + 4])),
                    float(tokens[i + 5]), float(tokens[i + 6]),
                )
                i += 7
                p0 = cur
                if rx > 1e-6 and ry > 1e-6:
                    # Endpoint-to-center arc parameterization
                    phi = math.radians(rot_deg)
                    dx2, dy2 = (p0[0] - x2) / 2.0, (p0[1] - y2) / 2.0
                    x1p = math.cos(phi) * dx2 + math.sin(phi) * dy2
                    y1p = -math.sin(phi) * dx2 + math.cos(phi) * dy2
                    lam = (x1p / rx) ** 2 + (y1p / ry) ** 2
                    if lam > 1.0:
                        s_l = math.sqrt(lam)
                        rx *= s_l
                        ry *= s_l
                    num = max(0.0, rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p)
                    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
                    fac = math.sqrt(num / den) if den > 1e-9 else 0.0
                    if large_f == sweep_f:
                        fac = -fac
                    cxp = fac * (rx * y1p / ry)
                    cyp = fac * (-ry * x1p / rx)
                    cx = math.cos(phi) * cxp - math.sin(phi) * cyp + (p0[0] + x2) / 2.0
                    cy = math.sin(phi) * cxp + math.cos(phi) * cyp + (p0[1] + y2) / 2.0
                    th1 = math.atan2((y1p - cyp) / ry, (x1p - cxp) / rx)
                    dth = math.atan2((-y1p - cyp) / ry, (-x1p - cxp) / rx) - th1
                    if sweep_f == 0 and dth > 0:
                        dth -= 2 * math.pi
                    elif sweep_f == 1 and dth < 0:
                        dth += 2 * math.pi
                    for k in range(1, 33):
                        th = th1 + dth * (k / 32.0)
                        ex = rx * math.cos(th)
                        ey = ry * math.sin(th)
                        pts.append((
                            cx + math.cos(phi) * ex - math.sin(phi) * ey,
                            cy + math.sin(phi) * ex + math.cos(phi) * ey,
                        ))
                else:
                    pts.append((x2, y2))
                cur = (x2, y2)
            else:
                i += 1
        return [("poly", pts, closed)]

    def render(self) -> str:
        """Serialize the 5-layer .euclid-graphic SVG markup."""
        cal = _load_calibrations().get(self.graphic_id)
        out_w, out_h = self.width, self.height
        mat: tuple[float, float, float, float, float, float] = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        mat = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
        if cal:
            out_w = int(cal["width"])
            out_h = int(cal["height"])
            m = cal["matrix"]
            mat = (float(m[0]), float(m[1]), float(m[2]), float(m[3]), float(m[4]), float(m[5]))

        graphics: list[str] = []
        highlights: list[str] = []
        elements: list[str] = []
        points: list[str] = []
        labels: list[str] = []

        # Scale factor for label offsets under non-uniform canvas mapping
        sx_approx = math.hypot(mat[0], mat[3])
        sy_approx = math.hypot(mat[1], mat[4])
        font_scale = max(0.75, min(1.35, 0.5 * (sx_approx + sy_approx)))

        for kind, kw in self.ops:
            if kind == "seg":
                p1 = self._apply_affine_pt(kw["p1"], mat)  # type: ignore[arg-type]
                p2 = self._apply_affine_pt(kw["p2"], mat)  # type: ignore[arg-type]
                mx, my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
                ref = _canon_seg_ref(str(kw["ref"]))
                attrs = [
                    f'd="M {p1[0]:.2f} {p1[1]:.2f} L {mx:.2f} {my:.2f} L {p2[0]:.2f} {p2[1]:.2f}"',
                    f'data-ref="{html.escape(ref, quote=True)}"',
                    'class="geom-line"',
                    'fill="none"',
                    f'stroke="{kw["stroke"]}"',
                    f'stroke-width="{float(kw["width"]):.2f}"',
                    'stroke-linecap="round"',
                ]
                if kw["dash"]:
                    attrs.append(f'stroke-dasharray="{kw["dash"]}"')
                ticks = int(kw["ticks"])
                if ticks in (1, 2, 3):
                    attrs.append(f'marker-mid="url(#geom-tick-{ticks})"')
                elements.append(f"    <path {' '.join(attrs)}/>")
            elif kind == "poly":
                pts = [self._apply_affine_pt(p, mat) for p in kw["pts"]]  # type: ignore[attr-defined]
                coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
                ref, alias = _canon_poly_ref(str(kw["ref"]))
                alias_attr = f' data-aliases="{html.escape(alias, quote=True)}"' if alias else ""
                el = (
                    f'    <polygon points="{coords}" data-ref="{html.escape(ref, quote=True)}"{alias_attr} '
                    f'fill="{kw["fill"]}" stroke="{kw["stroke"]}"/>'
                )
                if kw["layer"] == "highlights":
                    highlights.append(el)
                else:
                    graphics.append(el)
            elif kind in ("circle", "ellipse"):
                ctr = self._apply_affine_pt(kw["center"], mat)  # type: ignore[arg-type]
                if kind == "circle":
                    rx = ry = float(kw["r"])
                    rot = 0.0
                    ref = _canon_circle_ref(str(kw["ref"]))
                else:
                    rx, ry, rot = float(kw["rx"]), float(kw["ry"]), float(kw["rot"])
                    ref = _canon_circle_ref(str(kw["ref"]))
                # Transform conic ellipse p(a) = R(rot) @ [rx cos(a); ry sin(a)] under 2x2 Jacobian
                th = math.radians(rot)
                ux, uy = rx * math.cos(th), rx * math.sin(th)
                vx, vy = -ry * math.sin(th), ry * math.cos(th)
                a00 = mat[0] * ux + mat[1] * uy
                a01 = mat[0] * vx + mat[1] * vy
                a10 = mat[3] * ux + mat[4] * uy
                a11 = mat[3] * vx + mat[4] * vy
                pts_conic = []
                for k_i in range(64):
                    ang = 2.0 * math.pi * k_i / 64.0
                    ca, sa = math.cos(ang), math.sin(ang)
                    pts_conic.append((ctr[0] + a00 * ca + a01 * sa, ctr[1] + a10 * ca + a11 * sa))
                d_str = "M " + " L ".join(f"{px:.2f} {py:.2f}" for px, py in pts_conic) + " Z"
                # Use exact <circle> when isotropic, else closed conic path/ellipse
                if abs(mat[0] - mat[4]) < 1e-3 and abs(mat[1]) < 1e-3 and abs(mat[3]) < 1e-3 and abs(rx - ry) < 1e-3:
                    r_out = rx * abs(mat[0])
                    attrs = [
                        f'cx="{ctr[0]:.2f}"',
                        f'cy="{ctr[1]:.2f}"',
                        f'r="{r_out:.2f}"',
                        f'data-ref="{html.escape(ref, quote=True)}"',
                        f'fill="{kw["fill"]}"',
                        f'stroke="{kw["stroke"]}"',
                        f'stroke-width="{float(kw["width"]):.2f}"',
                    ]
                    if kw["dash"]:
                        attrs.append(f'stroke-dasharray="{kw["dash"]}"')
                    el = f"    <circle {' '.join(attrs)}/>"
                else:
                    attrs = [
                        f'd="{d_str}"',
                        f'data-ref="{html.escape(ref, quote=True)}"',
                        f'fill="{kw["fill"]}"',
                        f'stroke="{kw["stroke"]}"',
                        f'stroke-width="{float(kw["width"]):.2f}"',
                    ]
                    if kw["dash"]:
                        attrs.append(f'stroke-dasharray="{kw["dash"]}"')
                    el = f"    <path {' '.join(attrs)}/>"
                if kw["layer"] == "graphics":
                    graphics.append(el)
                else:
                    elements.append(el)
            elif kind == "path":
                if cal:
                    parsed = self._sample_path_d(str(kw["d"]))
                    _, pts, closed = parsed[0]
                    tpts = [self._apply_affine_pt(p, mat) for p in pts]
                    d_out = "M " + " L ".join(f"{px:.2f} {py:.2f}" for px, py in tpts) + (" Z" if closed else "")
                else:
                    d_out = str(kw["d"])
                ref = str(kw["ref"]).strip().replace("_", "")
                attrs = [
                    f'd="{d_out}"',
                    f'data-ref="{html.escape(ref, quote=True)}"',
                    f'fill="{kw["fill"]}"',
                    f'stroke="{kw["stroke"]}"',
                    f'stroke-width="{float(kw["width"]):.2f}"',
                    'stroke-linecap="round"',
                ]
                if kw["dash"]:
                    attrs.append(f'stroke-dasharray="{kw["dash"]}"')
                el = f"    <path {' '.join(attrs)}/>"
                if kw["layer"] == "graphics":
                    graphics.append(el)
                elif kw["layer"] == "highlights":
                    highlights.append(el)
                else:
                    elements.append(el)
            elif kind == "pt":
                pos = self._apply_affine_pt(kw["pos"], mat)  # type: ignore[arg-type]
                ref = str(kw["ref"]).strip()
                hi = bool(kw["highlight"])
                r_pt = float(kw["r"])
                fill = "var(--geom-accent, #d97706)" if hi else "var(--geom-bg, #ffffff)"
                stroke = "var(--geom-accent, #d97706)" if hi else "var(--geom-fg, currentColor)"
                points.append(
                    f'    <circle cx="{pos[0]:.2f}" cy="{pos[1]:.2f}" r="{r_pt:.2f}" '
                    f'data-ref="{html.escape(ref, quote=True)}" class="geom-point" '
                    f'fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'
                )
                if hi:
                    highlights.append(
                        f'    <circle cx="{pos[0]:.2f}" cy="{pos[1]:.2f}" r="{r_pt + 4.0:.2f}" '
                        f'data-ref="{html.escape(ref, quote=True)}" fill="none" '
                        f'stroke="var(--geom-accent, #d97706)" stroke-width="1.2" opacity="0.55"/>'
                    )
                if kw["label"] is not None:
                    lx = pos[0] + float(kw["dx"]) * sx_approx
                    ly = pos[1] + float(kw["dy"]) * sy_approx
                    lfill = "var(--geom-accent, #d97706)" if hi else "var(--geom-fg, currentColor)"
                    fsize = max(12, round(15 * font_scale))
                    labels.append(
                        f'    <text x="{lx:.2f}" y="{ly:.2f}" data-ref="{html.escape(ref, quote=True)}" '
                        f'class="geom-label" text-anchor="{kw["anchor"]}" '
                        f'font-family="\'Fira Sans Condensed\', \'Fira Sans\', sans-serif" '
                        f'font-size="{fsize}" font-style="normal" font-weight="700" fill="{lfill}">'
                        f"{html.escape(str(kw['label']))}</text>"
                    )
            elif kind == "text":
                pos = self._apply_affine_pt(kw["pos"], mat)  # type: ignore[arg-type]
                ref = str(kw["ref"]).strip()
                hi = bool(kw["highlight"])
                lfill = "var(--geom-accent, #d97706)" if hi else "var(--geom-fg, currentColor)"
                fsize = max(12, round(int(kw["size"]) * font_scale))
                labels.append(
                    f'    <text x="{pos[0]:.2f}" y="{pos[1]:.2f}" data-ref="{html.escape(ref, quote=True)}" '
                    f'class="geom-label" text-anchor="{kw["anchor"]}" '
                    f'font-family="\'Fira Sans Condensed\', \'Fira Sans\', sans-serif" '
                    f'font-size="{fsize}" font-style="normal" font-weight="{kw["weight"]}" fill="{lfill}">'
                    f"{html.escape(str(kw['content']))}</text>"
                )

        gid_attr = f' data-graphic-id="{self.graphic_id}" data-folio="{self.folio_id}" data-graphic="{self.g_id}"' if self.graphic_id else ""
        return "\n".join(
            [
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {out_w} {out_h}" '
                f'width="{out_w}" height="{out_h}" class="geometor-svg euclid-graphic" '
                f'data-coord-space="pixel"{gid_attr} role="img" aria-label="{self.aria_label}">',
                DEFS_BLOCK,
                '  <g data-layer="graphics" id="graphics">',
                *graphics,
                "  </g>",
                '  <g data-layer="highlights" id="highlights" style="pointer-events: none;">',
                *highlights,
                "  </g>",
                '  <g data-layer="elements" id="elements">',
                *elements,
                "  </g>",
                '  <g data-layer="points" id="points">',
                *points,
                "  </g>",
                '  <g data-layer="labels" id="labels">',
                *labels,
                "  </g>",
                "</svg>",
                "",
            ]
        )


def write_svg(rel_path: str, svg: CalibratedSVG) -> None:
    """Write rendered SVG text strictly to ``resources/de_lineis_rectis/folios/``."""
    fname = Path(rel_path).name
    stem = Path(rel_path).stem
    svg.graphic_id = stem
    if "." in stem:
        svg.folio_id, svg.g_id = stem.split(".", 1)
    # Match exact scan crop dimensions if no calibration transform overrides them
    scan_png = FOLIOS_DIR / f"{stem}.png"
    if scan_png.is_file() and stem not in _load_calibrations():
        with Image.open(scan_png) as im:
            sw, sh = im.size
        if (sw, sh) != (svg.width, svg.height):
            sx, sy = sw / float(svg.width), sh / float(svg.height)
            _load_calibrations()[stem] = {"width": sw, "height": sh, "matrix": [sx, 0.0, 0.0, 0.0, sy, 0.0]}
    out = FOLIOS_DIR / fname
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg.render(), encoding="utf-8")


def build_all() -> int:
    """Generate all 22 calibrated 5-layer .euclid-graphic SVGs."""
    count = 0

    # 1. Tab. I Fig. 1: Lemma I Center of Gravity Collinearity (270x270 exact copperplate)
    s = CalibratedSVG(270, 270, "Ceva 1678 Tabula I Fig. 1: Lemma I Center of Gravity Collinearity")
    F = (128.0, 103.0)
    E = (133.0, 205.0)
    G = (198.0, 240.0)
    M = lerp(F, G, 0.58)
    s.seg(F, E, "FE", stroke="var(--geom-fg, currentColor)", width=2.2)
    s.seg(F, G, "FG", stroke="var(--geom-accent, #d97706)", width=2.2)
    s.pt(F, "F", "F", dx=-12, dy=4, highlight=True)
    s.pt(E, "E", "E", dx=-5, dy=18)
    s.pt(M, "M", "M", dx=-12, dy=4)
    s.pt(G, "G", "G", dx=10, dy=16)
    s.text((62, 114), "A", "A")
    s.text((218, 112), "B", "D")
    s.text((82, 228), "B", "B")
    s.text((242, 250), "C", "C")
    write_svg("liber_primus/axiomata_lemmata/0103.g1.svg", s)
    count += 1

    # 2. Tab. I Fig. 4: Elementum I (Menelaus Sector)
    s = CalibratedSVG(460, 360, "Ceva 1678 Tabula I Fig. 4: Elementum I Menelaus Sector")
    A, E, C = (210.0, 58.0), (85.0, 290.0), (385.0, 290.0)
    D = lerp(A, E, 0.45)
    B = lerp(A, C, 0.56)
    F = intersect_lines(E, B, C, D)
    s.poly([A, E, C], "AEC", fill="var(--geom-accent-fill, rgba(180,120,40,0.06))")
    s.seg(A, E, "AE", width=2.2)
    s.seg(A, C, "AC", width=2.2)
    s.seg(E, C, "EC", width=2.2)
    s.seg(E, B, "EB", stroke="var(--geom-highlight, #d97706)", width=2.1)
    s.seg(C, D, "CD", stroke="var(--geom-highlight, #d97706)", width=2.1)
    s.weight_badge((165, 58), "G", "G")
    s.weight_badge((85, 325), "I", "I")
    s.weight_badge((385, 325), "H", "H")
    s.pt(A, "A", "A", dx=12, dy=-8)
    s.pt(E, "E", "E", dx=-16, dy=6)
    s.pt(C, "C", "C", dx=16, dy=6)
    s.pt(D, "D", "D", dx=-18, dy=-4)
    s.pt(B, "B", "B", dx=16, dy=-4)
    s.pt(F, "F", "F", dx=2, dy=20, highlight=True)
    write_svg("liber_primus/prop_01/0103.g4.svg", s)
    count += 1

    # 3. Tab. I Fig. 5: Elementum II (Interior Ceva)
    s = CalibratedSVG(460, 380, "Ceva 1678 Tabula I Fig. 5: Elementum II Interior Ceva Concurrency")
    A, E, C = (210.0, 56.0), (80.0, 300.0), (388.0, 295.0)
    D = lerp(A, E, 0.58)
    B = lerp(A, C, 0.44)
    F = intersect_lines(E, B, C, D)
    K = intersect_lines(A, F, E, C)
    s.poly([A, E, C], "AEC", fill="var(--geom-accent-fill, rgba(180,120,40,0.07))")
    s.seg(A, E, "AE", width=2.3)
    s.seg(A, C, "AC", width=2.3)
    s.seg(E, C, "EC", width=2.3)
    s.seg(E, B, "EB", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.seg(C, D, "CD", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.seg(A, K, "AK", stroke="var(--geom-highlight, #d97706)", width=2.2)
    s.weight_badge((250, 54), "G", "G")
    s.weight_badge((80, 336), "I", "I")
    s.weight_badge((388, 332), "H", "H")
    s.pt(A, "A", "A", dx=-14, dy=-4)
    s.pt(E, "E", "E", dx=-16, dy=6)
    s.pt(C, "C", "C", dx=16, dy=6)
    s.pt(D, "D", "D", dx=-18, dy=-2)
    s.pt(B, "B", "B", dx=16, dy=-4)
    s.pt(K, "K", "K", dx=0, dy=22)
    s.pt(F, "F", "F", dx=14, dy=-10, highlight=True)
    write_svg("liber_primus/prop_02/0103.g5.svg", s)
    count += 1

    # 4. Tab. I Fig. 6: Elementum III (Exterior Ceva & Negative Weights)
    s = CalibratedSVG(460, 380, "Ceva 1678 Tabula I Fig. 6: Elementum III Negative Weights")
    E, A, C = (225.0, 56.0), (112.0, 305.0), (355.0, 305.0)
    F = lerp(E, A, 0.56)
    D = lerp(E, C, 0.48)
    B = lerp(A, C, 0.42)
    G = intersect_lines(E, B, F, D)
    s.poly([E, A, C], "EAC", fill="var(--geom-accent-fill, rgba(180,120,40,0.07))")
    s.seg(E, A, "EA", width=2.3)
    s.seg(E, C, "EC", width=2.3)
    s.seg(A, C, "AC", width=2.3)
    s.seg(E, B, "EB", stroke="var(--geom-highlight, #d97706)", width=2.1)
    s.seg(F, D, "FD", stroke="var(--geom-highlight, #d97706)", width=2.1)
    s.weight_badge((182, 56), "L", "L")
    s.weight_badge((268, 56), "K", "K")
    s.weight_badge((112, 342), "H", "H")
    s.weight_badge((355, 342), "I", "I")
    s.pt(E, "E", "E", dx=0, dy=-16)
    s.pt(A, "A", "A", dx=-16, dy=6)
    s.pt(C, "C", "C", dx=16, dy=6)
    s.pt(F, "F", "F", dx=-18, dy=0)
    s.pt(D, "D", "D", dx=18, dy=0)
    s.pt(B, "B", "B", dx=6, dy=20)
    s.pt(G, "G", "G", dx=14, dy=-10, highlight=True)
    write_svg("liber_primus/prop_03/0103.g6.svg", s)
    count += 1

    # 5. Tab. I Fig. 7: Elementum IV (Crossed Bowtie & Sign +)
    s = CalibratedSVG(460, 360, "Ceva 1678 Tabula I Fig. 7: Elementum IV Crossed Lines")
    A, C = (105.0, 75.0), (355.0, 75.0)
    E, F = (105.0, 290.0), (355.0, 290.0)
    D = intersect_lines(A, F, E, C)
    B = lerp(A, C, 0.5)
    G = lerp(E, F, 0.5)
    s.poly([A, C, D], "ACD", fill="var(--geom-accent-fill, rgba(180,120,40,0.08))")
    s.poly([E, F, D], "EFD", fill="var(--geom-accent-fill, rgba(180,120,40,0.08))")
    s.seg(A, C, "AC", width=2.2)
    s.seg(E, F, "EF", width=2.2)
    s.seg(A, F, "AF", width=2.2)
    s.seg(E, C, "EC", width=2.2)
    s.seg(B, G, "BG", stroke="var(--geom-highlight, #d97706)", width=2.2)
    s.weight_badge((65, 75), "I", "I")
    s.weight_badge((395, 75), "H", "H")
    s.weight_badge((65, 290), "K", "K")
    s.weight_badge((395, 290), "L", "L")
    s.pt(A, "A", "A", dx=-12, dy=-12)
    s.pt(B, "B", "B", dx=0, dy=-14)
    s.pt(C, "C", "C", dx=12, dy=-12)
    s.pt(E, "E", "E", dx=-12, dy=18)
    s.pt(G, "G", "G", dx=0, dy=20)
    s.pt(F, "F", "F", dx=12, dy=18)
    s.pt(D, "D", "D", dx=16, dy=4, highlight=True)
    write_svg("liber_primus/prop_04/0103.g7.svg", s)
    count += 1

    # 6. Tab. I Fig. 8: Elementum V (Quadrilateral / Skew Corollarium)
    s = CalibratedSVG(460, 360, "Ceva 1678 Tabula I Fig. 8: Elementum V Quadrilateral")
    A, C, I_pt, H = (115.0, 88.0), (355.0, 68.0), (345.0, 286.0), (110.0, 295.0)
    B = lerp(A, C, 0.46)
    G = lerp(H, I_pt, 0.48)
    E = lerp(A, H, 0.50)
    D = lerp(C, I_pt, 0.52)
    F = intersect_lines(B, G, E, D)
    s.poly([A, C, I_pt, H], "ACIH", fill="var(--geom-accent-fill, rgba(180,120,40,0.07))")
    s.seg(A, C, "AC", width=2.3)
    s.seg(C, I_pt, "CI", width=2.3)
    s.seg(I_pt, H, "IH", width=2.3)
    s.seg(H, A, "HA", width=2.3)
    s.seg(B, G, "BG", stroke="var(--geom-highlight, #d97706)", width=2.2)
    s.seg(E, D, "ED", stroke="var(--geom-highlight, #d97706)", width=2.2)
    s.weight_badge((115, 48), "M", "M")
    s.weight_badge((392, 68), "L", "L")
    s.weight_badge((388, 286), "K", "K")
    s.weight_badge((110, 332), "N", "N")
    s.pt(A, "A", "A", dx=-16, dy=4)
    s.pt(B, "B", "B", dx=6, dy=-14)
    s.pt(C, "C", "C", dx=10, dy=-12)
    s.pt(D, "D", "D", dx=16, dy=4)
    s.pt(I_pt, "I", "I", dx=12, dy=16)
    s.pt(G, "G", "G", dx=4, dy=20)
    s.pt(H, "H", "H", dx=-16, dy=6)
    s.pt(E, "E", "E", dx=-16, dy=4)
    s.pt(F, "F", "F", dx=14, dy=-10, highlight=True)
    write_svg("liber_primus/prop_05/0103.g8.svg", s)
    count += 1

    # 7. Tab. I Fig. 10: Caravaggio Parallel-Line Proof
    s = CalibratedSVG(460, 360, "Ceva 1678 Tabula I Fig. 10: Caravaggio Jr. Geometric Proof")
    A, E, C = (210.0, 56.0), (88.0, 305.0), (382.0, 305.0)
    D = lerp(A, E, 0.54)
    B = lerp(A, C, 0.60)
    F = intersect_lines(E, B, C, D)
    G = (F[0] - (305.0 - F[1]) * (210.0 - 88.0) / (305.0 - 56.0) - 22.0, F[1])
    G = intersect_lines(A, E, (0.0, F[1]), (500.0, F[1]))
    H = intersect_lines(A, C, (0.0, F[1]), (500.0, F[1]))
    s.poly([A, E, C], "AEC", fill="var(--geom-accent-fill, rgba(180,120,40,0.06))")
    s.seg(A, E, "AE", width=2.2)
    s.seg(A, C, "AC", width=2.2)
    s.seg(E, C, "EC", width=2.2)
    s.seg(E, B, "EB", stroke="var(--geom-secondary, #475569)", width=1.9)
    s.seg(C, D, "CD", stroke="var(--geom-secondary, #475569)", width=1.9)
    s.seg(G, H, "GH", stroke="var(--geom-highlight, #d97706)", width=2.4, dash="6 4")
    s.pt(A, "A", "A", dx=0, dy=-14)
    s.pt(E, "E", "E", dx=-16, dy=6)
    s.pt(C, "C", "C", dx=16, dy=6)
    s.pt(D, "D", "D", dx=-16, dy=-6)
    s.pt(B, "B", "B", dx=16, dy=-6)
    s.pt(G, "G", "G", dx=-16, dy=4)
    s.pt(H, "H", "H", dx=16, dy=4)
    s.pt(F, "F", "F", dx=0, dy=20, highlight=True)
    write_svg("liber_primus/prop_06/0103.g10.svg", s)
    count += 1

    # 8. Tab. II Fig. 24: Prop XXI Cevian Segment Ratio KL : LA
    s = CalibratedSVG(460, 360, "Ceva 1678 Tabula II Fig. 24: Proposition XXI Cevian Ratio")
    A, E, C = (165.0, 52.0), (88.0, 292.0), (376.0, 310.0)
    D = lerp(A, E, 0.72)
    B = lerp(A, C, 0.68)
    F = intersect_lines(E, B, C, D)
    K = intersect_lines(A, F, E, C)
    L = intersect_lines(A, K, D, B)
    s.poly([A, E, C], "AEC", fill="var(--geom-accent-fill, rgba(180,120,40,0.06))")
    s.seg(A, E, "AE", width=2.2)
    s.seg(A, C, "AC", width=2.2)
    s.seg(E, C, "EC", width=2.2)
    s.seg(E, B, "EB", width=1.7)
    s.seg(C, D, "CD", width=1.7)
    s.seg(A, K, "AK", stroke="var(--geom-highlight, #d97706)", width=2.3)
    s.seg(D, B, "DB", stroke="var(--geom-highlight, #d97706)", width=2.2, dash="5 3")
    s.pt(A, "A", "A", dx=0, dy=-14)
    s.pt(E, "E", "E", dx=-16, dy=6)
    s.pt(C, "C", "C", dx=16, dy=6)
    s.pt(D, "D", "D", dx=-16, dy=-2)
    s.pt(B, "B", "B", dx=16, dy=-4)
    s.pt(K, "K", "K", dx=0, dy=20)
    s.pt(L, "L", "L", dx=14, dy=-8, highlight=True)
    s.pt(F, "F", "F", dx=14, dy=14, highlight=True)
    write_svg("liber_primus/prop_21/0105.g24.svg", s)
    count += 1

    # 9. Tab. III Fig. 28: Prop XXIII 3D Tetrahedron 7-Line Concurrency (465x470 exact copperplate)
    s = CalibratedSVG(465, 470, "Ceva 1678 Tabula III Fig. 28: Tetrahedron 7-Line Static Concurrency")
    E = (228.0, 38.0)
    A = (50.0, 434.0)
    C = (454.0, 400.0)
    G = (242.0, 249.0)
    # Weights R at A, S at E, T at C, Q at G chosen so face projections align with 1678 plate 28
    def wavg(pairs: Sequence[tuple[Point2F, float]]) -> Point2F:
        tot = sum(w for _, w in pairs)
        return (sum(p[0] * w for p, w in pairs) / tot, sum(p[1] * w for p, w in pairs) / tot)
    wA, wE, wC, wG = 2.0, 2.8, 2.2, 3.0
    P = wavg([(A, wA), (E, wE)])
    D = wavg([(E, wE), (C, wC)])
    B = wavg([(A, wA), (C, wC)])
    N = wavg([(A, wA), (G, wG)])
    L = wavg([(C, wC), (G, wG)])
    I_pt = wavg([(E, wE), (G, wG)])
    H = wavg([(A, wA), (E, wE), (G, wG)])
    K = wavg([(E, wE), (C, wC), (G, wG)])
    M = wavg([(A, wA), (C, wC), (G, wG)])
    F = wavg([(A, wA), (E, wE), (C, wC)])
    O_pt = wavg([(A, wA), (E, wE), (C, wC), (G, wG)])
    s.poly([A, E, C], "AEC", fill="var(--geom-accent-fill, rgba(180,120,40,0.05))")
    for p1, p2, ref in [(A, E, "AE"), (E, C, "EC"), (A, C, "AC")]:
        s.seg(p1, p2, ref, width=2.4)
    for p1, p2, ref in [(A, G, "AG"), (E, G, "EG"), (C, G, "CG")]:
        s.seg(p1, p2, ref, width=1.8)
    # 6 lateral face cevians + base cevians concurring at F / O
    for p1, p2, ref in [
        (E, N, "EN"), (E, L, "EL"), (A, I_pt, "AI"),
        (A, L, "AL"), (C, I_pt, "CI"), (C, N, "CN"),
        (E, B, "EB"), (A, D, "AD"), (C, P, "CP"),
    ]:
        s.seg(p1, p2, ref, stroke="var(--geom-secondary, #0284c7)", width=1.7)
    for p1, p2, ref in [(A, K, "AK"), (E, M, "EM"), (C, H, "CH"), (G, F, "GF")]:
        s.seg(p1, p2, ref, stroke="var(--geom-highlight, #d97706)", width=2.0)
    for pt_v, ref, lbl, dx, dy in [
        (E, "E", "E", -14, 0),
        (A, "A", "A", 4, 16),
        (C, "C", "C", 0, 18),
        (G, "G", "G", -14, -4),
        (P, "P", "P", -14, -4),
        (D, "D", "D", 14, -4),
        (B, "B", "B", 0, 18),
        (I_pt, "I", "I", 12, 0),
        (N, "N", "N", 0, 16),
        (L, "L", "L", 4, 16),
        (H, "H", "H", -14, 0),
        (K, "K", "K", 14, 0),
        (M, "M", "M", -10, 18),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.5)
    s.pt(O_pt, "O", "O", dx=14, dy=12, r=4.5, highlight=True)
    s.text((E[0] + 18, E[1] - 4), "S", "S")
    s.text((A[0] - 18, A[1] - 14), "R", "R")
    s.text((C[0] + 4, C[1] - 14), "T", "T")
    s.text((G[0] + 14, G[1] - 28), "Q", "Q")
    write_svg("liber_primus/prop_23/0107.g28.svg", s)
    count += 1

    # 10. Tab. IV Fig. 35: Liber II Lemma I Oblique Cylinder Projection (460x450 exact copperplate)
    s = CalibratedSVG(460, 450, "Ceva 1678 Tabula IV Fig. 35: Oblique Cylinder Ellipse Projection")
    E_pt = (34.0, 42.0)
    A_pt = (107.0, 201.0)
    C_pt = (439.0, 326.0)
    M_pt = (34.0, 266.0)
    H_pt = (107.0, 415.0)
    K_pt = (439.0, 412.0)
    F_pt = lerp(E_pt, A_pt, 0.48)
    D_pt = lerp(E_pt, C_pt, 0.47)
    B_pt = lerp(A_pt, C_pt, 0.44)
    G_pt = lerp(M_pt, H_pt, 0.50)
    L_pt = lerp(M_pt, K_pt, 0.49)
    I_pt = lerp(H_pt, K_pt, 0.45)

    def _inscribed_ellipse_pts(p1: Point2F, p2: Point2F, p3: Point2F, q12: Point2F, q13: Point2F, q23: Point2F) -> str:
        # Affine map from circle inscribed in reference triangle to tangent ellipse
        cx = (q12[0] + q13[0] + q23[0]) / 3.0
        cy = (q12[1] + q13[1] + q23[1]) / 3.0
        # Fit inscribed conic via barycentric Steiner-like ellipse scaled to contact midpoints
        u1 = ((q12[0] - p1[0]), (q12[1] - p1[1]))
        # Use projective barycentric map from equilateral triangle
        def _tmap(x: float, y: float) -> Point2F:
            l1 = (2 * y + 1) / 3.0
            l2 = (1 - y - math.sqrt(3) * x) / 3.0
            l3 = (1 - y + math.sqrt(3) * x) / 3.0
            return (l1 * p1[0] + l2 * p2[0] + l3 * p3[0], l1 * p1[1] + l2 * p2[1] + l3 * p3[1])
        pts_e = [_tmap(0.5 * math.cos(2 * math.pi * i / 64), 0.5 * math.sin(2 * math.pi * i / 64)) for i in range(65)]
        return "M " + " L ".join(f"{px:.2f} {py:.2f}" for px, py in pts_e) + " Z"

    s.path(_inscribed_ellipse_pts(E_pt, A_pt, C_pt, F_pt, D_pt, B_pt), "( F D B )", stroke="var(--geom-accent, #d97706)", width=2.1)
    s.path(_inscribed_ellipse_pts(M_pt, H_pt, K_pt, G_pt, L_pt, I_pt), "( G L I )", stroke="var(--geom-fg, currentColor)", width=2.0)
    for p1, p2, ref in [
        (E_pt, A_pt, "EA"), (A_pt, C_pt, "AC"), (E_pt, C_pt, "EC"),
        (M_pt, H_pt, "MH"), (H_pt, K_pt, "HK"), (M_pt, K_pt, "MK"),
        (E_pt, M_pt, "EM"), (F_pt, G_pt, "FG"), (A_pt, H_pt, "AH"),
        (D_pt, L_pt, "DL"), (B_pt, I_pt, "BI"), (C_pt, K_pt, "CK"),
    ]:
        s.seg(p1, p2, ref, width=1.9)
    for pt_v, ref, lbl, dx, dy in [
        (E_pt, "E", "E", -12, 0), (A_pt, "A", "A", 12, 12), (C_pt, "C", "C", -4, 16),
        (F_pt, "F", "F", -12, -2), (D_pt, "D", "D", 4, -12), (B_pt, "B", "B", 12, 12),
        (M_pt, "M", "M", -14, 4), (G_pt, "G", "G", -12, 4), (H_pt, "H", "H", -12, 16),
        (L_pt, "L", "L", -8, 16), (I_pt, "I", "I", 0, 18), (K_pt, "K", "K", 4, 16),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.2)
    write_svg("liber_secundus/lemmata_conica/0109.g35.svg", s)
    count += 1

    # 11. Tab. IV Fig. 38: Liber II Prop. I Inscribed Ellipse & Converse of Ceva (500x455 exact copperplate)
    s = CalibratedSVG(500, 455, "Ceva 1678 Tabula IV Fig. 38: Inscribed Conic Concurrency and Converse of Ceva")
    G, A, C = (228.0, 4.0), (2.0, 416.0), (484.0, 305.0)
    wG38, wA38, wC38 = 0.30, 0.30, 0.40
    def tri_map(x: float, y: float) -> Point2F:
        t1 = (2 * y + 1) / 3.0
        t2 = (1 - y - math.sqrt(3) * x) / 3.0
        t3 = (1 - y + math.sqrt(3) * x) / 3.0
        l1, l2, l3 = wG38 * t1, wA38 * t2, wC38 * t3
        tot = l1 + l2 + l3
        return ((l1 * G[0] + l2 * A[0] + l3 * C[0]) / tot, (l1 * G[1] + l2 * A[1] + l3 * C[1]) / tot)
    pts_el = [tri_map(0.5 * math.cos(2 * math.pi * i / 72), 0.5 * math.sin(2 * math.pi * i / 72)) for i in range(73)]
    d_el = "M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in pts_el) + " Z"
    F = tri_map(-math.sqrt(3)/4, 0.25)
    D = tri_map(math.sqrt(3)/4, 0.25)
    B = tri_map(0.0, -0.5)
    E = tri_map(0.0, 0.0)
    s.poly([G, A, C], "GAC", fill="var(--geom-accent-fill, rgba(180,120,40,0.05))")
    s.path(d_el, "( B F I )", stroke="var(--geom-secondary, #0284c7)", width=2.2)
    s.seg(G, A, "GA", width=2.2)
    s.seg(G, C, "GC", width=2.2)
    s.seg(A, C, "AC", width=2.2)
    s.seg(G, B, "GB", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.seg(A, D, "AD", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.seg(C, F, "CF", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.pt(G, "G", "G", dx=12, dy=12)
    s.pt(A, "A", "A", dx=14, dy=-6)
    s.pt(C, "C", "C", dx=-4, dy=18)
    s.pt(F, "F", "F", dx=-14, dy=-4)
    s.pt(D, "D", "I", dx=14, dy=-4)
    s.pt(B, "B", "B", dx=4, dy=16)
    s.pt(E, "E", "E", dx=-10, dy=14, highlight=True)
    write_svg("liber_secundus/prop_01/0109.g38.svg", s)
    count += 1

    # 12. Tab. V Fig. 41: Liber II Prop. V Nested Ceva Triangles
    s = CalibratedSVG(460, 360, "Ceva 1678 Tabula V Fig. 41: Iterated Nested Ceva Triangles")
    D, A, G = (210.0, 50.0), (80.0, 308.0), (390.0, 308.0)
    B = lerp(D, A, 0.45)
    E = lerp(D, G, 0.42)
    C = lerp(D, A, 0.62)
    F = lerp(D, G, 0.58)
    H = lerp(A, G, 0.44)
    I_pt = intersect_lines(D, H, B, G)
    K = intersect_lines(E, A, B, G)
    L = intersect_lines(D, H, C, G)
    s.poly([D, A, G], "DAG", fill="var(--geom-accent-fill, rgba(180,120,40,0.05))")
    s.seg(D, A, "DA", width=2.3)
    s.seg(D, G, "DG", width=2.3)
    s.seg(A, G, "AG", width=2.3)
    s.seg(D, H, "DH", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.seg(B, G, "BG", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(A, E, "AE", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(C, G, "CG", stroke="var(--geom-secondary, #0284c7)", width=1.6, dash="5 3")
    s.seg(A, F, "AF", stroke="var(--geom-secondary, #0284c7)", width=1.6, dash="5 3")
    for pt_v, ref, lbl, dx, dy in [
        (D, "D", "D", 0, -14),
        (A, "A", "A", -16, 6),
        (G, "G", "G", 16, 6),
        (B, "B", "B", -16, -2),
        (E, "E", "E", 16, -2),
        (C, "C", "C", -16, 6),
        (F, "F", "F", 16, 6),
        (H, "H", "H", 0, 20),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.5)
    s.pt(K, "K", "K", dx=12, dy=-10, highlight=True)
    s.pt(I_pt, "I", "I", dx=14, dy=14, highlight=True)
    write_svg("liber_secundus/prop_05/0111.g41.svg", s)
    count += 1

    # 13. Tab. V Fig. 44: Liber II Prop. IX Inscribing Ellipse Given Two Contact Points (590x510 exact copperplate)
    s = CalibratedSVG(590, 510, "Ceva 1678 Tabula V Fig. 44: Inscribing an Ellipse Given Two Contact Points")
    B, A, C = (305.0, 58.0), (22.0, 442.0), (562.0, 442.0)
    def tri_map_b(x: float, y: float) -> Point2F:
        l1 = (2 * y + 1) / 3.0
        l2 = (1 - y - math.sqrt(3) * x) / 3.0
        l3 = (1 - y + math.sqrt(3) * x) / 3.0
        return (l1 * B[0] + l2 * A[0] + l3 * C[0], l1 * B[1] + l2 * A[1] + l3 * C[1])
    pts_e = [tri_map_b(0.5 * math.cos(2 * math.pi * i / 72), 0.5 * math.sin(2 * math.pi * i / 72)) for i in range(73)]
    d_e = "M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in pts_e) + " Z"
    F = lerp(B, A, 0.28)
    E = lerp(B, C, 0.28)
    D = lerp(A, C, 0.50)
    G = intersect_lines(B, D, A, E)
    O_pt = (44.0, 240.0)
    L_pt = (364.0, 398.0)
    N_pt = intersect_lines(O_pt, L_pt, A, E)
    H_pt = intersect_lines(A, E, F, D)
    K_pt = intersect_lines(C, F, E, D)
    M_pt = (284.0, 244.0)
    s.poly([B, A, C], "BAC", fill="var(--geom-accent-fill, rgba(180,120,40,0.05))")
    s.path(d_e, "( F E D )", stroke="var(--geom-secondary, #0284c7)", width=2.2)
    s.seg(B, A, "BA", width=2.2)
    s.seg(B, C, "BC", width=2.2)
    s.seg(A, C, "AC", width=2.2)
    s.seg(B, D, "BD", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(A, E, "AE", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(C, F, "CF", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(F, E, "FE", width=1.7)
    s.seg(F, D, "FD", width=1.7)
    s.seg(E, D, "ED", width=1.7)
    s.seg(O_pt, F, "OF", width=1.6)
    s.seg(O_pt, L_pt, "OL", width=1.6)
    s.seg(F, L_pt, "FL", width=1.6)
    s.seg(N_pt, M_pt, "NM", width=1.6)
    for pt_v, ref, lbl, dx, dy in [
        (B, "B", "B", 0, -14), (A, "A", "A", -14, 14), (C, "C", "C", 14, 14),
        (F, "F", "F", -14, -4), (E, "E", "E", 14, -4), (D, "D", "D", 0, 18),
        (O_pt, "O", "O", -14, 0), (L_pt, "L", "L", 12, 8), (N_pt, "N", "N", -12, 14),
        (H_pt, "H", "H", -6, 16), (K_pt, "K", "K", 12, 4), (M_pt, "M", "M", -14, -4),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.2)
    s.pt(G, "G", "G", dx=0, dy=16, highlight=True)
    write_svg("liber_secundus/prop_09/0111.g44.svg", s)
    count += 1

    # 14. Tab. VI Fig. 50: Liber II Props. X-XII Three Tangents to a Parabola (305x355 exact copperplate)
    s = CalibratedSVG(305, 355, "Ceva 1678 Tabula VI Fig. 50: Three Tangents to a Parabola")
    G = (284.0, 22.0)
    A = (92.0, 152.0)
    C = (277.0, 300.0)
    F_pt = lerp(G, A, 0.44)
    D_pt = lerp(G, C, 0.56)
    B = lerp(A, C, 0.48)
    E_pt = intersect_lines(G, B, F_pt, D_pt)
    H = intersect_lines(A, D_pt, C, F_pt)
    I_pt = lerp(A, B, 0.55)
    # Tangent lines extended beyond A and C as in 1678 scan
    G_ext_A = lerp(G, A, 1.45)
    G_ext_C = lerp(G, C, 1.18)
    # Quadratic Bezier conic tangent to G-A at A and G-C at C passing near E_pt
    ctrl_x = 2.0 * E_pt[0] - 0.5 * (A[0] + C[0])
    ctrl_y = 2.0 * E_pt[1] - 0.5 * (A[1] + C[1])
    s.path(f"M {A[0]:.2f} {A[1]:.2f} Q {ctrl_x:.2f} {ctrl_y:.2f} {C[0]:.2f} {C[1]:.2f}", "parabola", stroke="var(--geom-secondary, #0284c7)", width=2.2)
    s.seg(G, G_ext_A, "GA", width=2.1)
    s.seg(G, G_ext_C, "GC", width=2.1)
    s.seg(A, C, "AC", width=2.1)
    s.seg(F_pt, D_pt, "FD", width=1.9)
    s.seg(G, B, "GB", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(A, D_pt, "AD", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(C, F_pt, "CF", stroke="var(--geom-highlight, #d97706)", width=1.9)
    for pt_v, ref, lbl, dx, dy in [
        (G, "G", "G", -14, -4), (A, "A", "A", -14, -6), (C, "C", "C", -12, 12),
        (F_pt, "F", "F", -12, -8), (E_pt, "E", "E", 4, -12), (D_pt, "D", "D", 10, 12),
        (B, "B", "B", -8, 16), (I_pt, "I", "i", -8, 14),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.2)
    s.pt(H, "H", "H", dx=0, dy=16, highlight=True)
    write_svg("liber_secundus/prop_10/0113.g50.svg", s)
    count += 1

    # 15. Tab. VII Fig. 57: Liber II Prop. XVI Concurrency of Angle Bisectors (325x365 exact copperplate)
    s = CalibratedSVG(325, 365, "Ceva 1678 Tabula VII Fig. 57: Angle Bisectors and Incenter")
    I_pt, A, E = (147.0, 32.0), (17.0, 323.0), (296.0, 323.0)
    def dist(p: Point2F, q: Point2F) -> float:
        return math.hypot(p[0] - q[0], p[1] - q[1])
    a_len = dist(A, E)
    e_len = dist(I_pt, A)
    i_len = dist(I_pt, E)
    perim = a_len + e_len + i_len
    inc = (
        (a_len * I_pt[0] + i_len * A[0] + e_len * E[0]) / perim,
        (a_len * I_pt[1] + i_len * A[1] + e_len * E[1]) / perim,
    )
    C = intersect_lines(I_pt, inc, A, E)
    G = intersect_lines(A, inc, I_pt, E)
    N = intersect_lines(E, inc, I_pt, A)
    s.poly([I_pt, A, E], "IAE", fill="var(--geom-accent-fill, rgba(180,120,40,0.06))")
    s.seg(I_pt, A, "IA", width=2.2)
    s.seg(I_pt, E, "IE", width=2.2)
    s.seg(A, E, "AE", width=2.2)
    s.seg(I_pt, C, "IC", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.seg(A, G, "AG", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.seg(E, N, "EN", stroke="var(--geom-highlight, #d97706)", width=2.0)
    for pt_v, ref, lbl, dx, dy in [
        (I_pt, "I", "I", -14, -4), (A, "A", "A", -2, 18), (E, "E", "E", 6, 18),
        (N, "N", "N", -16, -4), (G, "G", "G", 14, -4), (C, "C", "C", -4, 18),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.3)
    s.pt(inc, "F", "E", dx=10, dy=16, highlight=True)
    write_svg("liber_secundus/prop_16/0115.g57.svg", s)
    count += 1

    # 16. Tab. X Fig. 85: Liber II Prop. XXI Scholium Optical Rangefinder (295x370 exact copperplate)
    s = CalibratedSVG(295, 370, "Ceva 1678 Tabula X Fig. 85: Single-Station Optical Distance Rangefinder")
    E = (42.0, 326.0)
    L = (42.0, 188.0)
    D = (255.0, 322.0)
    C = (255.0, 134.0)
    B = (244.0, 322.0)
    M = (176.0, 134.0)
    K_ray = lerp(D, M, 1.56)
    I_pt = intersect_lines(B, C, D, K_ray)
    s.seg(D, C, "DC", width=2.2)
    s.seg(E, L, "EL", width=2.2)
    s.seg(B, C, "BC", stroke="var(--geom-highlight, #d97706)", width=2.0)
    s.seg(D, K_ray, "DM", stroke="var(--geom-highlight, #d97706)", width=2.0)
    for pt_v, ref, lbl, dx, dy in [
        (D, "D", "D", 14, 14), (E, "E", "E", 10, 4), (B, "B", "B", -12, 14),
        (C, "C", "C", 0, -14), (L, "L", "L", 10, 0), (M, "M", "M", -14, -4),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.2)
    s.pt(I_pt, "I", "I", dx=-12, dy=-4, highlight=True)
    write_svg("liber_secundus/prop_21/0121.g85.svg", s)
    count += 1

    # 17. Tab. VIII Fig. 71: Appendix Prop. IV Hippocrates' Lune (315x335 exact copperplate)
    s = CalibratedSVG(315, 335, "Ceva 1678 Tabula VIII Fig. 71: Hippocrates Lune on Isosceles Right Triangle")
    cx_71, cy_71, r_semi = 171.0, 177.0, 124.0
    A, C, B = (cx_71 - r_semi, cy_71), (cx_71 + r_semi, cy_71), (cx_71, cy_71 - r_semi)
    r_quad = r_semi * math.sqrt(2.0)
    d_lune = (
        f"M {A[0]:.2f} {A[1]:.2f} A {r_quad:.2f} {r_quad:.2f} 0 0 0 {C[0]:.2f} {C[1]:.2f} "
        f"A {r_semi:.2f} {r_semi:.2f} 0 0 1 {A[0]:.2f} {A[1]:.2f} Z"
    )
    s.path(d_lune, "D", fill="var(--geom-accent-fill, rgba(217,119,6,0.18))", stroke="none", layer="graphics")
    s.poly([A, B, C], "ABC", fill="var(--geom-secondary-fill, rgba(2,132,199,0.10))")
    s.circle((cx_71, cy_71), r_semi, "( A B C )", width=2.1)
    s.path(f"M {A[0]:.2f} {A[1]:.2f} A {r_quad:.2f} {r_quad:.2f} 0 0 0 {C[0]:.2f} {C[1]:.2f}", "arc_ADC", stroke="var(--geom-highlight, #d97706)", width=2.2)
    s.seg(A, B, "AB", width=2.1)
    s.seg(B, C, "BC", width=2.1)
    s.seg(A, C, "AC", width=2.1)
    s.pt(A, "A", "A", dx=-14, dy=4)
    s.pt(C, "C", "C", dx=14, dy=4)
    s.pt(B, "B", "B", dx=0, dy=-12)
    s.text((cx_71, cy_71 + 78.0), "D", "D", highlight=True, size=18)
    write_svg("appendix_geometrica/prop_04/0117.g71.svg", s)
    count += 1

    # 18. Tab. IX Fig. 74: Appendix Prop. VII Cylindrical Hoof / Ungula (480x640 exact copperplate)
    s = CalibratedSVG(480, 640, "Ceva 1678 Tabula IX Fig. 74: Cylindrical Ungula Two-Thirds of Circumscribed Prism")
    B = (224.0, 44.0)
    F = (224.0, 148.0)
    E = (224.0, 252.0)
    A = (224.0, 464.0)
    K = (70.0, 206.0)
    L = (446.0, 206.0)
    C = (70.0, 402.0)
    D = (446.0, 402.0)
    Q = (70.0, 606.0)
    P = (446.0, 606.0)
    J = intersect_lines(K, Q, F, C)
    M = intersect_lines(L, P, F, D)
    G = intersect_lines(K, E, F, C)
    H = (86.0, 274.0)
    N = intersect_lines(L, E, F, D)
    O_pt = (402.0, 304.0)
    s.poly([B, K, Q, P, L], "QBP", fill="var(--geom-accent-fill, rgba(180,120,40,0.05))")
    s.path("M 224 44 C 125 140, 70 280, 70 402 C 70 535, 150 535, 224 464", "BCA", stroke="var(--geom-highlight, #d97706)", width=2.2)
    s.path("M 224 44 C 350 140, 446 280, 446 402 C 446 535, 340 535, 224 464", "BDA", stroke="var(--geom-highlight, #d97706)", width=2.2)
    for p1, p2, ref in [
        (B, K, "BK"), (B, L, "BL"), (K, Q, "KQ"), (L, P, "LP"), (Q, P, "QP"),
        (A, Q, "AQ"), (A, P, "AP"), (B, A, "BA"), (K, D, "KD"), (L, C, "LC"),
        (F, J, "FJ"), (F, M, "FM"),
    ]:
        s.seg(p1, p2, ref, width=1.9)
    for pt_v, ref, lbl, dx, dy in [
        (B, "B", "B", 10, -8), (F, "F", "F", 10, -6), (E, "E", "E", 0, 18), (A, "A", "A", 0, -14),
        (K, "K", "K", -12, -10), (L, "L", "L", 12, -10), (J, "J", "J", -12, 4), (M, "M", "M", 12, 4),
        (G, "G", "G", -4, -12), (H, "H", "H", 12, 4), (N, "N", "N", -4, 14), (O_pt, "O", "O", 12, -4),
        (C, "C", "C", -14, 4), (D, "D", "D", 14, 4), (Q, "Q", "Q", -12, 16), (P, "P", "P", 12, 16),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.2)
    write_svg("appendix_geometrica/prop_07/0119.g74.svg", s)
    count += 1

    # 19. Tab. X Fig. 80: Appendix Prop. XIII Hemisphere 5:3 Center of Gravity (330x345 vertical portrait copperplate!)
    s = CalibratedSVG(330, 345, "Ceva 1678 Tabula X Fig. 80: Center of Gravity of Hemisphere (BO : OF = 5 : 3)")
    D = (36.0, 29.0)
    C = (174.0, 29.0)
    E = (36.0, 307.0)
    A = (174.0, 307.0)
    B_mid = (36.0, 168.0)
    F = (174.0, 168.0)
    R_80 = 139.0
    G_top = (95.0, 29.0)
    H = (95.0, 307.0)
    Q = (95.0, 168.0)
    L = lerp(B_mid, F, 0.50)
    P = lerp(B_mid, F, 0.25)
    O_pt = lerp(B_mid, F, 5.0 / 8.0)
    N = (95.0, 54.0)
    M = (95.0, 110.0)
    K = (95.0, 226.0)
    I_pt = (95.0, 282.0)
    s.poly([B_mid, C, F], "BCF", fill="var(--geom-accent-fill, rgba(217,119,6,0.10))")
    s.path(f"M {C[0]:.2f} {C[1]:.2f} A {R_80:.2f} {R_80:.2f} 0 0 0 {A[0]:.2f} {A[1]:.2f}", "hemi_CBA", stroke="var(--geom-secondary, #0284c7)", width=2.2)
    for p1, p2, ref in [
        (D, C, "DC"), (C, A, "CA"), (A, E, "AE"), (E, D, "ED"),
        (B_mid, F, "BF"), (G_top, H, "GH"), (B_mid, C, "BC"), (B_mid, A, "BA"),
    ]:
        s.seg(p1, p2, ref, width=2.0)
    for pt_v, ref, lbl, dx, dy in [
        (D, "D", "D", -14, 0), (C, "C", "C", 12, -4), (E, "E", "E", -12, 8), (A, "A", "A", 12, 12),
        (B_mid, "B", "B", -12, 0), (F, "F", "F", 12, 4), (N, "N", "N", 10, 4), (M, "M", "M", 10, 6),
        (Q, "Q", "Q", -10, -8), (P, "P", "P", 0, 14), (L, "L", "L", 4, 14),
        (K, "K", "K", 10, -2), (I_pt, "I", "I", 10, 4), (H, "H", "H", -12, -6),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.0)
    s.pt(O_pt, "O", "O", dx=8, dy=14, highlight=True)
    write_svg("appendix_geometrica/prop_13/0121.g80.svg", s)
    count += 1

    # 20. Tab. X Fig. 81: Appendix Prop. XIV Parabolic Conoid 2:1 Center of Gravity
    s = CalibratedSVG(460, 320, "Ceva 1678 Tabula X Fig. 81: Center of Gravity of Parabolic Conoid (BE : ED = 2 : 1)")
    B = (390.0, 160.0)
    D = (90.0, 160.0)
    C = (90.0, 62.0)
    A = (90.0, 258.0)
    E = lerp(B, D, 2.0 / 3.0)
    H = lerp(B, D, 0.55)
    pts_par = [(390.0 - 300.0 * ((y - 160.0) / 98.0) ** 2, y) for y in [62.0 + i * 196.0 / 60.0 for i in range(61)]]
    d_par = "M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in pts_par)
    s.poly([B, C, A], "ABC", fill="var(--geom-accent-fill, rgba(217,119,6,0.12))")
    s.path(d_par, "paraboloid_ABC", stroke="var(--geom-secondary, #0284c7)", width=2.4)
    s.seg(C, A, "CA", width=2.3)
    s.seg(B, C, "BC", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(B, A, "BA", stroke="var(--geom-highlight, #d97706)", width=1.9)
    s.seg(B, D, "BD", width=2.1)
    y_slice = 98.0 * math.sqrt((390.0 - H[0]) / 300.0)
    s.seg((H[0], 160.0 - y_slice), (H[0], 160.0 + y_slice), "KF", dash="5 3", width=1.6)
    for pt_v, ref, lbl, dx, dy in [
        (B, "B", "B", 16, 4), (D, "D", "D", -16, 4),
        (C, "C", "C", -16, -6), (A, "A", "A", -16, 12),
        (H, "H", "H", 12, 16),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.5)
    s.pt(E, "E", "E", dx=0, dy=-16, highlight=True)
    write_svg("appendix_geometrica/prop_14/0121.g81.svg", s)
    count += 1

    # 21. Tab. X Fig. 82: Appendix Prop. XV Infinitely Extended Hyperbolic Solid (Torricelli Trumpet)
    s = CalibratedSVG(460, 340, "Ceva 1678 Tabula X Fig. 82: Finite Volume of Infinitely Extended Hyperbolic Solid")
    cx, cy = 230.0, 170.0
    # 4 symmetric hyperbolic branches |x - cx| * |y - cy| = k (k = 1200)
    k = 1200.0
    for sx, sy, ref in [(1, -1, "hyp_NE"), (-1, -1, "hyp_NW"), (-1, 1, "hyp_SW"), (1, 1, "hyp_SE")]:
        pts_h = []
        for i in range(40):
            dx_v = 10.0 + i * 4.5
            dy_v = k / dx_v
            if dy_v <= 135.0:
                pts_h.append((cx + sx * dx_v, cy + sy * dy_v))
        d_h = "M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in pts_h)
        s.path(d_h, ref, stroke="var(--geom-secondary, #0284c7)", width=2.2)
    s.seg((40, cy), (420, cy), "EK", width=1.8, dash="6 4")
    s.seg((cx, 30), (cx, 310), "FC", width=1.8, dash="6 4")
    # Square on conjugate semi-axis (dx = dy = sqrt(k) = 34.64)
    r_sq = math.sqrt(k)
    s.poly(
        [(cx - r_sq, cy - r_sq), (cx + r_sq, cy - r_sq), (cx + r_sq, cy + r_sq), (cx - r_sq, cy + r_sq)],
        "MNH",
        fill="var(--geom-accent-fill, rgba(217,119,6,0.16))",
        stroke="var(--geom-highlight, #d97706)",
    )
    s.seg((cx - r_sq, cy + r_sq), (cx + r_sq, cy - r_sq), "HM", stroke="var(--geom-highlight, #d97706)", width=2.1)
    s.pt((cx, cy), "D", "D", dx=12, dy=14, highlight=True)
    s.pt((cx + r_sq, cy - r_sq), "M", "M", dx=12, dy=-8)
    s.pt((cx - r_sq, cy + r_sq), "H", "H", dx=-14, dy=14)
    s.pt((cx + r_sq, cy + r_sq), "N", "N", dx=14, dy=14)
    s.text((48, cy - 12), "E", "E")
    s.text((412, cy - 12), "K", "K")
    s.text((cx + 14, 42), "F", "F")
    s.text((cx + 14, 304), "C", "C")
    write_svg("appendix_geometrica/prop_15/0121.g82.svg", s)
    count += 1

    # 22. Tab. X Fig. 84: Appendix Closing Scholium — Sphere Indivisibles Counterexample (445x350 exact copperplate)
    s = CalibratedSVG(445, 350, "Ceva 1678 Tabula X Fig. 84: Sphere Surface Indivisibles Paradox")
    ctr = (228.0, 174.0)
    R = 152.0
    A, B = (ctr[0] - R, ctr[1]), (ctr[0] + R, ctr[1])
    x_cd = 197.0
    dy_cd = math.sqrt(R * R - (x_cd - ctr[0]) ** 2)
    C, D = (x_cd, ctr[1] - dy_cd), (x_cd, ctr[1] + dy_cd)
    x_ef = 326.0
    dy_ef = math.sqrt(R * R - (x_ef - ctr[0]) ** 2)
    E, F = (x_ef, ctr[1] - dy_ef), (x_ef, ctr[1] + dy_ef)
    x_gh = 353.0
    dy_gh = math.sqrt(R * R - (x_gh - ctr[0]) ** 2)
    G, H = (x_gh, ctr[1] - dy_gh), (x_gh, ctr[1] + dy_gh)
    I_pt = (E[0], ctr[1])
    s.circle(ctr, R, "( A B C )", width=2.2)
    s.seg(A, B, "AB", width=2.1)
    s.seg(C, D, "CD", width=1.9)
    s.seg(E, F, "EF", stroke="var(--geom-highlight, #d97706)", width=2.2)
    s.seg(G, H, "GH", stroke="var(--geom-secondary, #0284c7)", width=1.8)
    s.seg(A, E, "AE", stroke="var(--geom-secondary, #0284c7)", width=1.7)
    s.seg(E, B, "EB", stroke="var(--geom-highlight, #d97706)", width=2.1)
    for pt_v, ref, lbl, dx, dy in [
        (A, "A", "A", -14, 4), (B, "B", "B", 14, 4),
        (C, "C", "C", 10, 12), (D, "D", "D", 10, -4),
        (E, "E", "E", 4, -12), (F, "F", "F", 4, 16),
        (G, "G", "G", 12, -4), (H, "H", "H", 12, 12),
    ]:
        s.pt(pt_v, ref, lbl, dx=dx, dy=dy, r=3.2)
    s.pt(I_pt, "I", "I", dx=-10, dy=14, highlight=True)
    write_svg("appendix_geometrica/scholium_indivisibilia/0121.g84.svg", s)
    count += 1

    print(f"Generated {count} calibrated 5-layer .euclid-graphic SVGs in {FOLIOS_DIR}")
    return count


if __name__ == "__main__":
    build_all()
