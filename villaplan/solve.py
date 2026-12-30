"""Room placement as a constraint problem. Rooms are rectangles on a grid that must fill the footprint exactly."""
from dataclasses import dataclass

from ortools.sat.python import cp_model

from .brief import GRID, Brief, Floor, units

DOOR = 1.5  # metres of shared wall needed before two rooms can have a door between them


class NoLayout(Exception):
    pass


@dataclass(frozen=True)
class Placed:
    name: str
    x: float
    y: float
    w: float
    d: float
    opens_to: str | None
    window: bool

    @property
    def area(self) -> float:
        return self.w * self.d


def solve_villa(brief: Brief, seconds: float = 20, seed: int = 1) -> dict[str, list[Placed]]:
    return {f.name: solve_floor(f, brief.core, seconds, seed) for f in brief.floors}


def solve_floor(floor: Floor, core, seconds: float, seed: int) -> list[Placed]:
    m = cp_model.CpModel()
    W, D = units(floor.width), units(floor.depth)
    box, xs, ys, areas = {}, [], [], []

    def add(name, x, y, w, d):
        x2, y2 = m.new_int_var(0, W, ""), m.new_int_var(0, D, "")
        xs.append(m.new_interval_var(x, w, x2, ""))
        ys.append(m.new_interval_var(y, d, y2, ""))
        box[name] = (x, y, x2, y2, w, d)

    cx, cy, cw, cd = (units(v) for v in core)
    add("Core", cx, cy, cw, cd)
    areas.append(cw * cd)
    stretch = []
    for r in floor.rooms:
        side = units(r.min_side)
        w, d = m.new_int_var(side, W, ""), m.new_int_var(side, D, "")
        a = m.new_int_var(int(r.min_area / GRID**2), int(r.max_area / GRID**2), "")
        m.add_multiplication_equality(a, [w, d])
        add(r.name, m.new_int_var(0, W, ""), m.new_int_var(0, D, ""), w, d)
        areas.append(a)
        if r.name != "Hall":
            gap = m.new_int_var(0, max(W, D), "")
            m.add_abs_equality(gap, w - d)
            stretch.append(gap)
    m.add_no_overlap_2d(xs, ys)
    m.add(sum(areas) == W * D)  # no dead space

    for r in floor.rooms:
        if r.name == "Hall":
            _touch(m, box["Hall"], box["Core"], units(DOOR))
        else:
            _touch(m, box[r.name], box[r.opens_to], units(DOOR))
        if r.window:
            x, y, x2, y2, *_ = box[r.name]
            _any(m, [[x == 0], [y == 0], [x2 == W], [y2 == D]])
    m.minimize(sum(stretch))  # squarer rooms are easier to furnish

    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = seconds
    s.parameters.random_seed = seed
    s.parameters.num_workers = 8
    status = s.solve(m)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise NoLayout(f"{floor.name}: {s.status_name(status).lower()} after {seconds} s")
    spec = {r.name: r for r in floor.rooms}
    out = []
    for name, (x, y, _, _, w, d) in box.items():
        v = [s.value(k) * GRID for k in (x, y, w, d)]
        r = spec.get(name)
        out.append(Placed(name, *v, (None if name == "Core" else "Core" if name == "Hall" else r.opens_to),
                          bool(r and r.window)))
    return out


def _any(m, options):
    flags = []
    for conditions in options:
        b = m.new_bool_var("")
        for c in conditions:
            m.add(c).only_enforce_if(b)
        flags.append(b)
    m.add_bool_or(flags)


def _touch(m, a, b, length):
    """a and b share at least `length` of wall."""
    ax, ay, ax2, ay2, *_ = a
    bx, by, bx2, by2, *_ = b
    over_y = [ay2 - by >= length, by2 - ay >= length, ay2 - ay >= length, by2 - by >= length]
    over_x = [ax2 - bx >= length, bx2 - ax >= length, ax2 - ax >= length, bx2 - bx >= length]
    _any(m, [[ax2 == bx, *[c for c in over_y if not isinstance(c, bool)]],
             [bx2 == ax, *[c for c in over_y if not isinstance(c, bool)]],
             [ay2 == by, *[c for c in over_x if not isinstance(c, bool)]],
             [by2 == ay, *[c for c in over_x if not isinstance(c, bool)]]])
