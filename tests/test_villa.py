import dataclasses
from pathlib import Path

import ezdxf
import pytest

from villaplan import NoLayout, load_brief, solve_villa
from villaplan.brief import check
from villaplan.draw import LAYERS, to_pdf, write
from villaplan.geometry import build, problems
from villaplan.solve import Placed

BRIEF = Path(__file__).parent.parent / "examples" / "villa.json"


@pytest.fixture(scope="session")
def brief():
    return load_brief(BRIEF)


@pytest.fixture(scope="session")
def layout(brief):
    return solve_villa(brief, seconds=12)


@pytest.fixture(scope="session")
def drawing(brief, layout, tmp_path_factory):
    path = tmp_path_factory.mktemp("out") / "villa.dxf"
    write(brief, layout, path)
    return path


def test_every_floor_passes_the_independent_checks(brief, layout):
    for f in brief.floors:
        assert problems(layout[f.name], f.width, f.depth) == []


def test_core_is_in_the_same_place_on_every_floor(brief, layout):
    spots = {(p.x, p.y, p.w, p.d) for rooms in layout.values() for p in rooms if p.name == "Core"}
    assert spots == {brief.core}


def test_rooms_respect_their_sizes(brief, layout):
    for f in brief.floors:
        placed = {p.name: p for p in layout[f.name]}
        for r in f.rooms:
            p = placed[r.name]
            assert r.min_area - 1e-6 <= p.area <= r.max_area + 1e-6
            assert min(p.w, p.d) >= r.min_side


def test_checks_catch_a_bad_layout():
    rooms = [Placed("Hall", 0, 0, 4, 4, None, False), Placed("Room", 3, 0, 4, 4, "Hall", False)]
    found = problems(rooms, 6, 4)
    assert any("overlaps" in p for p in found) and any("leaves the footprint" in p for p in found)


def test_impossible_brief_says_so(brief):
    ground = brief.floors[0]
    huge = tuple(dataclasses.replace(r, min_area=60, max_area=90) if r.name == "Living" else
                 dataclasses.replace(r, min_area=60, max_area=90) if r.name == "Majlis" else
                 dataclasses.replace(r, min_area=60, max_area=90) if r.name == "Dining" else r for r in ground.rooms)
    bad = dataclasses.replace(brief, floors=(dataclasses.replace(ground, rooms=huge),))
    with pytest.raises(NoLayout):
        solve_villa(bad, seconds=5)


def test_footprint_that_breaks_the_setbacks_is_refused(brief):
    wide = dataclasses.replace(brief.floors[0], width=15)
    with pytest.raises(ValueError, match="setbacks"):
        check(dataclasses.replace(brief, floors=(wide,)))


def test_dxf_is_in_metres_with_clean_layers(drawing):
    doc = ezdxf.readfile(drawing)
    assert doc.header["$INSUNITS"] == 6
    assert not doc.audit().errors
    used = {e.dxf.layer for e in doc.modelspace()}
    assert used <= set(LAYERS) and {"A-WALL", "A-DOOR", "A-WINDOW", "A-CORE", "A-TEXT", "A-DIMS"} <= used


def test_walls_in_the_dxf_match_the_plot(drawing, brief):
    xs = [x for e in ezdxf.readfile(drawing).modelspace().query('LWPOLYLINE[layer=="A-WALL"]') for x, *_ in e.get_points()]
    assert min(xs) == pytest.approx(brief.side)


def test_openings_cut_the_walls(brief, layout):
    f = brief.floors[0]
    g = build(layout[f.name], entrance=True)
    assert all(g["walls"].intersection(o).length < 1e-6 for o in g["doors"] + g["windows"])


def test_door_leaves_close_over_their_openings(drawing, brief, layout):
    arcs = {(round(a.dxf.center.x, 3), round(a.dxf.center.y, 3), round(a.dxf.radius, 3))
            for a in ezdxf.readfile(drawing).modelspace().query('ARC[layer=="A-DOOR"]')}
    for i, f in enumerate(brief.floors):
        for d in build(layout[f.name], entrance=i == 0)["doors"]:
            x, y = min(d.coords)
            assert (round(x + brief.side + i * (brief.plot_width + 6), 3), round(y + brief.front, 3), round(d.length, 3)) in arcs


def test_pdf_is_written(drawing):
    pdf = drawing.with_suffix(".pdf")
    to_pdf(drawing, pdf)
    assert pdf.read_bytes().startswith(b"%PDF") and pdf.stat().st_size > 10_000
