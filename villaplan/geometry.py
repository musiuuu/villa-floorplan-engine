"""Walls, doors and windows from the solved rectangles, plus the checks a layout must pass before it is drawn."""
from shapely import LineString, Polygon, box, unary_union

from .solve import Placed

OUTER, INNER = 0.25, 0.15   # wall thickness, metres
DOOR, MAIN_DOOR, WINDOW = 0.9, 1.2, 1.5


def rect(p: Placed) -> Polygon:
    return box(p.x, p.y, p.x + p.w, p.y + p.d)


def longest(geom) -> LineString | None:
    lines = [g for g in getattr(geom, "geoms", [geom]) if g.geom_type == "LineString" and g.length > 0]
    return max(lines, key=lambda g: g.length, default=None)


def centred(line: LineString, length: float) -> LineString:
    a, b = line.length / 2 - length / 2, line.length / 2 + length / 2
    return LineString([line.interpolate(a), line.interpolate(b)])


def build(rooms: list[Placed], entrance: bool) -> dict:
    """entrance: put a main door on the hall's or first public room's street side (y = 0)."""
    by = {p.name: rect(p) for p in rooms}
    outline = unary_union(list(by.values()))
    edge = outline.exterior
    inner = unary_union([g.exterior for g in by.values()]).difference(edge.buffer(1e-6))
    walls = unary_union([outline.difference(outline.buffer(-OUTER, join_style="mitre")),
                         inner.buffer(INNER / 2, cap_style="square", join_style="mitre")])
    doors, windows = [], []
    for p in rooms:
        if p.opens_to:
            wall = longest(by[p.name].intersection(by[p.opens_to]))
            doors.append(centred(wall, DOOR))
        if p.window:
            windows.append(centred(longest(by[p.name].intersection(edge)), WINDOW))
    if entrance:
        street = LineString([(outline.bounds[0], 0), (outline.bounds[2], 0)])
        spots = {p.name: longest(by[p.name].intersection(street)) for p in rooms if p.name != "Core"}
        name = "Hall" if spots.get("Hall") is not None else max(
            (n for n in spots if spots[n] is not None), key=lambda n: spots[n].length)
        line = spots[name]
        start = LineString([line.interpolate(0.4), line.interpolate(0.4 + MAIN_DOOR)])
        doors.append(start)
    openings = unary_union([o.buffer(OUTER + 0.01, cap_style="flat") for o in doors + windows])
    return {"rooms": by, "outline": outline, "walls": walls.intersection(outline).difference(openings), "doors": doors, "windows": windows}


def problems(rooms: list[Placed], width: float, depth: float) -> list[str]:
    """Independent of the solver, so a modelling mistake there can't pass unnoticed."""
    found, by = [], {p.name: rect(p) for p in rooms}
    foot = box(0, 0, width, depth)
    names = list(by)
    for i, a in enumerate(names):
        if not foot.covers(by[a]):
            found.append(f"{a} leaves the footprint")
        for b in names[i + 1:]:
            if by[a].intersection(by[b]).area > 1e-6:
                found.append(f"{a} overlaps {b}")
    if abs(unary_union(list(by.values())).area - foot.area) > 1e-6:
        found.append("dead space left in the footprint")
    for p in rooms:
        if p.opens_to:
            wall = longest(by[p.name].intersection(by[p.opens_to]))
            if wall is None or wall.length < DOOR + INNER:
                found.append(f"no room for a door from {p.name} to {p.opens_to}")
        if p.window:
            wall = longest(by[p.name].intersection(foot.exterior))
            if wall is None or wall.length < WINDOW:
                found.append(f"no outside wall for a window in {p.name}")
    return found
