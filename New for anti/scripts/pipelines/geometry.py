"""Simplify GEM lines without filling gaps or inferring underwater sections."""
from __future__ import annotations

import math

import numpy as np
import shapely


def km(a, b):
    r = math.radians
    x = math.sin(r(b[1] - a[1]) / 2) ** 2 + math.cos(r(a[1])) * math.cos(r(b[1])) * math.sin(r(b[0] - a[0]) / 2) ** 2
    return 12742 * math.asin(min(1.0, math.sqrt(x)))


def lines_of(geom) -> list[np.ndarray]:
    """GEM stores some routes as thousands of two-point parts; join them first."""
    if geom is None or geom.is_empty:
        return []
    merged = shapely.line_merge(shapely.union_all(shapely.get_parts(geom)) if len(shapely.get_parts(geom)) < 4000 else geom)
    return [np.asarray(p.coords)[:, :2] for p in shapely.get_parts(merged) if p.geom_type == "LineString" and p.length > 0]


def thin(xy: np.ndarray, tol: float, digits: int) -> list[list[float]]:
    c = np.round(np.asarray(shapely.simplify(shapely.LineString(xy), tol).coords), digits)
    keep = [c[0].tolist()] + [b.tolist() for a, b in zip(c, c[1:]) if not np.array_equal(a, b)]
    return keep if len(keep) > 1 else []
