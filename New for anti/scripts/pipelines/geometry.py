"""GEM route geometry: thin it for the web and mark where it runs under the sea.

GEM gives no onshore/offshore field, so "sea" is an estimate computed here: a stretch of the
line lying outside Natural Earth 1:10m land. Runs shorter than MIN_RUN_KM
(river mouths, harbours, coast generalisation) take their neighbour's side.
Straight-line routes ("very low") are never split: where they cross water says
nothing about the pipe.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import shapely

STEP = 0.04        # degrees between land/sea samples
MIN_RUN_KM = 8.0


def km(a, b):
    r = math.radians
    x = math.sin(r(b[1] - a[1]) / 2) ** 2 + math.cos(r(a[1])) * math.cos(r(b[1])) * math.sin(r(b[0] - a[0]) / 2) ** 2
    return 12742 * math.asin(min(1.0, math.sqrt(x)))


def unwrap(poly):
    """Undo the fold where a ring jumps from +180 to -180 (Chukotka, Fiji)."""
    xy = shapely.get_coordinates(poly.exterior)
    if np.abs(np.diff(xy[:, 0])).max(initial=0) <= 180:
        return [poly]
    east = lambda c: np.column_stack([np.where(c[:, 0] < -100, c[:, 0] + 360, c[:, 0]), c[:, 1]])
    ring = lambda r: east(shapely.get_coordinates(r))
    whole = shapely.make_valid(shapely.Polygon(ring(poly.exterior), [ring(r) for r in poly.interiors]), method="structure", keep_collapsed=False)
    back = shapely.transform(whole.intersection(shapely.box(180, -90, 360, 90)), lambda c: c - [360, 0])
    return [q for g in (whole.intersection(shapely.box(-180, -90, 180, 90)), back) for q in shapely.get_parts(g) if q.geom_type == "Polygon"]


class Land:
    """Land polygons cut into tiles, so a point test reads a few edges."""

    def __init__(self, path: Path):
        g = json.loads(Path(path).read_text(encoding="utf-8"))
        # The quantised coastline crosses itself. Repair part by part and by
        # structure: the default (linework) repair turns whole areas inside out.
        parts = [q for f in g["features"] for q in shapely.get_parts(shapely.geometry.shape(f["geometry"]))]
        parts = [q for p in parts for q in unwrap(p)]
        fixed = [shapely.make_valid(q, method="structure", keep_collapsed=False) for q in parts]
        polys = [q for p in fixed for q in shapely.get_parts(p) if q.geom_type == "Polygon" and q.area]
        tiles = []
        tree = shapely.STRtree(polys)
        for x in range(-180, 180, 5):
            for y in range(-60, 90, 5):
                box = shapely.box(x, y, x + 5, y + 5)
                for i in tree.query(box, predicate="intersects"):
                    piece = polys[i].intersection(box)
                    if piece.area:
                        tiles.append(piece)
        self.tree = shapely.STRtree(tiles)

    def contains(self, xy: np.ndarray) -> np.ndarray:
        out = np.zeros(len(xy), bool)
        hit, _ = self.tree.query(shapely.points(xy), predicate="intersects")
        out[hit] = True
        return out


def lines_of(geom) -> list[np.ndarray]:
    """GEM stores some routes as thousands of two-point parts; join them first."""
    if geom is None or geom.is_empty:
        return []
    merged = shapely.line_merge(shapely.union_all(shapely.get_parts(geom)) if len(shapely.get_parts(geom)) < 4000 else geom)
    return [np.asarray(p.coords)[:, :2] for p in shapely.get_parts(merged) if p.geom_type == "LineString" and p.length > 0]


def split_sea(xy: np.ndarray, land: Land) -> list[tuple[bool, np.ndarray]]:
    pts = [xy[0]]
    for a, b in zip(xy, xy[1:]):
        n = max(1, int(math.ceil(max(abs(b - a)) / STEP)))
        pts.extend(a + (b - a) * k / n for k in range(1, n + 1))
    pts = np.array(pts)
    sea = ~land.contains((pts[:-1] + pts[1:]) / 2)
    runs = []  # [is_sea, first, last+1] over the small steps
    for i, s in enumerate(sea):
        if runs and runs[-1][0] == s:
            runs[-1][2] = i + 1
        else:
            runs.append([bool(s), i, i + 1])
    length = lambda r: sum(km(pts[i], pts[i + 1]) for i in range(r[1], r[2]))
    while len(runs) > 1:
        sizes = [length(r) for r in runs]
        i = int(np.argmin(sizes))
        if sizes[i] >= MIN_RUN_KM:
            break
        runs[i][0] = not runs[i][0]
        joined = []
        for r in runs:
            if joined and joined[-1][0] == r[0]:
                joined[-1][2] = r[2]
            else:
                joined.append(r)
        runs = joined
    if len(runs) == 1 and runs[0][0] and length(runs[0]) < MIN_RUN_KM:
        runs[0][0] = False
    return [(r[0], pts[r[1]:r[2] + 1]) for r in runs]


def thin(xy: np.ndarray, tol: float, digits: int) -> list[list[float]]:
    c = np.round(np.asarray(shapely.simplify(shapely.LineString(xy), tol).coords), digits)
    keep = [c[0].tolist()] + [b.tolist() for a, b in zip(c, c[1:]) if not np.array_equal(a, b)]
    return keep if len(keep) > 1 else []


def legs(geom, land: Land | None):
    """[(is_sea, points)] at source detail (a light 100 m thinning first)."""
    out = []
    for xy in lines_of(geom):
        xy = np.asarray(shapely.simplify(shapely.LineString(xy), 0.001).coords)
        out += split_sea(xy, land) if land is not None else [(False, xy)]
    return out
