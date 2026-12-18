"""Check reference polygons without inferring jurisdiction or moving a point."""
import math

import numpy as np
from shapely import Point, STRtree, get_parts, get_rings
from shapely.geometry import shape
from shapely import from_wkb, make_valid
from pyogrio.raw import read
from fetch_gem import SOURCES, verify


def boundaries(cache):
    path = cache / SOURCES["ne10m"]["public_file"]
    verify("ne10m", path.read_bytes())
    meta, _, geometries, columns = read(str(path), columns=[
        "ADMIN", "ISO_A3", "ADM0_A3", "SUBREGION"])
    if meta["crs"] != "EPSG:4326":
        raise ValueError("Unexpected boundary CRS")
    features, exceptions = [], []
    for geom, values in zip(from_wkb(geometries), zip(*columns)):
        r = dict(zip(meta["fields"], values))
        if r["ADM0_A3"] == "ATA":
            continue
        code = r["ISO_A3"]
        if code == "-99":
            adm = r["ADM0_A3"]
            code = {"FRA": "FRA", "NOR": "NOR", "KOS": "XKX"}.get(adm, "NE:" + adm)
            exceptions.append(dict(id=code, name=r["ADMIN"], adm0_a3=adm, iso_a3="-99"))
        if not geom.is_valid:
            if code != "EGY":
                raise ValueError(f"Invalid boundary: {code}")
            geom = make_valid(geom)
        features.append(dict(id=code, properties=dict(name=r["ADMIN"], region=r["SUBREGION"]),
                             geometry=geom))
    world = World(dict(features=features))
    if len(set(world.ids)) != len(features):
        raise ValueError("Repeated boundary ID")
    world.special = exceptions + [x for x in world.special if x["id"] in {"ESH", "PSE", "TWN"}]
    world.regions = {f["id"]: f["properties"]["region"] for f in features}
    return world


class World:
    def __init__(self, geojson):
        features = [f for f in geojson["features"] if f["id"] != "ATA"]
        self.names = [f["properties"]["name"] for f in features]
        self.ids = [f["id"] for f in features]
        self.countries = {i for i in self.ids if len(i) == 3 and i.isalpha()}
        self.special = [{"id": i, "name": n} for i, n in zip(self.ids, self.names)
                        if i not in self.countries or i in {"ESH", "PSE", "TWN"}]
        polygons = [shape(g) if isinstance(g, dict) else g for g in (f["geometry"] for f in features)]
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
