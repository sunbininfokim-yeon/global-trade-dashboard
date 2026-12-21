"""Check the app's polygons without inferring jurisdiction or moving a point."""
import math

import numpy as np
from shapely import Point, STRtree, get_parts, get_rings
from shapely.geometry import shape


class World:
    def __init__(self, geojson):
        features = [f for f in geojson["features"] if f["id"] != "ATA"]
        self.names = [f["properties"]["name"] for f in features]
        self.ids = [f["id"] for f in features]
        self.countries = {i for i in self.ids if len(i) == 3 and i.isalpha()}
        self.special = [{"id": i, "name": n} for i, n in zip(self.ids, self.names)
                        if i not in self.countries or i in {"ESH", "PSE", "TWN"}]
        polygons = [shape(f["geometry"]) for f in features]
        self.tree = STRtree(polygons)
        # Keep the original straight lon/lat segments, including interior rings.
        edges = []
        for i, polygon in enumerate(polygons):
            for ring in get_rings(get_parts(polygon)):
                coords = list(ring.coords)
                edges.extend((i, x, y, u-x, v-y)
                             for (x, y), (u, v) in zip(coords, coords[1:])
                             if (x, y) != (u, v))
        idx, self.x, self.y, self.dx, self.dy = np.array(edges).T
        self.index = idx.astype(int)

    def edge_distances(self, lon, lat):
        # Local tangent plane at the observation. Wrap longitude at the dateline.
        w = math.cos(math.radians(lat))
        x = ((self.x - lon + 180) % 360 - 180) * w
        y = self.y - lat
        dx, dy = self.dx * w, self.dy
        t = np.clip(-(x*dx + y*dy) / (dx*dx + dy*dy), 0, 1)
        squared = (x + t*dx)**2 + (y + t*dy)**2
        distances = np.full(len(self.ids), np.inf)
        np.minimum.at(distances, self.index, squared)
        return np.sqrt(distances) * (math.pi * 6371.0088 / 180)

    def check(self, iso, location, threshold):
        lon, lat = location["lon"], location["lat"]
        if lon is None or lat is None:
            return None, {"reason": "no_point"}
        hits = sorted(self.tree.query(Point(lon, lat), predicate="intersects"))
        offshore = location["setting"] == "offshore"
        if any(self.ids[i] == iso for i in hits):
            return ("offshore_ok" if offshore else "ok"), {}
        distances = self.edge_distances(lon, lat)
        nearest = hits[0] if hits else int(distances.argmin())
        other = self.ids[nearest]
        km = float(distances[self.ids.index(iso)]) if iso in self.countries else None
        detail = dict(map_id=other, map_name=self.names[nearest],
                      own_km=round(km, 3) if km is not None else None)
        if hits:
            reason = "inside_other"
        elif km is None:
            reason = "missing_feature"
        elif offshore:
            if other == iso:
                return "offshore_ok", detail
            reason = "offshore_other"
        elif km <= threshold:
            return "near_border", detail
        else:
            reason = "outside_tolerance"
        return "mismatch", dict(detail, reason=reason)
