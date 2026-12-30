"""The input: plot, setbacks, stair core and the rooms wanted on each floor. All lengths in metres."""
import json
from dataclasses import dataclass

GRID = 0.5  # metres; every wall centre line sits on this grid


@dataclass(frozen=True)
class Room:
    name: str
    min_area: float
    max_area: float
    min_side: float = 2.0
    window: bool = False      # must touch an outside wall
    opens_to: str = "Hall"    # the room its door leads to


@dataclass(frozen=True)
class Floor:
    name: str
    width: float              # footprint, inside the setbacks
    depth: float
    rooms: tuple[Room, ...]


@dataclass(frozen=True)
class Brief:
    plot_width: float
    plot_depth: float
    front: float
    rear: float
    side: float
    core: tuple[float, float, float, float]   # x, y, width, depth, measured from the footprint's corner
    floors: tuple[Floor, ...]


def units(metres: float) -> int:
    n = round(metres / GRID)
    if abs(n * GRID - metres) > 1e-9:
        raise ValueError(f"{metres} m is not on the {GRID} m grid")
    return n


def load_brief(path) -> Brief:
    raw = json.load(open(path))
    s, plot = raw["setbacks"], raw["plot"]
    brief = Brief(plot["width"], plot["depth"], s["front"], s["rear"], s["side"], tuple(raw["core"]),
                  tuple(Floor(f["name"], f["width"], f["depth"], tuple(Room(**r) for r in f["rooms"]))
                        for f in raw["floors"]))
    check(brief)
    return brief


def check(b: Brief) -> None:
    max_w, max_d = b.plot_width - 2 * b.side, b.plot_depth - b.front - b.rear
    cx, cy, cw, cd = b.core
    for f in b.floors:
        if f.width > max_w or f.depth > max_d:
            raise ValueError(f"{f.name}: footprint {f.width} x {f.depth} m breaks the setbacks (max {max_w} x {max_d} m)")
        if cx + cw > f.width or cy + cd > f.depth:
            raise ValueError(f"{f.name}: the stair core falls outside the footprint")
        names = [r.name for r in f.rooms]
        if len(set(names)) != len(names) or "Hall" not in names:
            raise ValueError(f"{f.name}: room names must be unique and include a Hall")
        for r in f.rooms:
            if r.name != "Hall" and r.opens_to not in names:
                raise ValueError(f"{f.name}: {r.name} opens to {r.opens_to}, which doesn't exist")
