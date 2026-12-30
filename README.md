# villa-floorplan-engine

Give it a plot, setbacks, a stair core and a list of rooms. It returns floor plans for the whole villa as a layered DXF in metres, plus a PDF. It's plain Python, so the server needs no Revit, AutoCAD or Grasshopper.

![Ground floor, first floor and annex from the example brief](docs/example.png)

This is the output for [examples/villa.json](examples/villa.json), with no manual edits.

## Run it

```bash
pip install -e '.[dev]'
python -m villaplan examples/villa.json --out out
pytest
```

You get `out/villa.dxf`, `out/villa.pdf` and a PNG preview. `--seconds` sets the solver's time limit per floor.

## How it works

1. **`brief.py`** reads the JSON and refuses a footprint that breaks the setbacks or leaves the core outside.
2. **`solve.py`** places the rooms with OR-Tools (CP-SAT) on a 0.5 m grid. Rooms can't overlap and must fill the footprint. Each needs enough shared wall for its door, and an outside wall if it has a window. The core is a fixed input, so it's in the same place on every floor. Among valid plans, it prefers squarer rooms.
3. **`geometry.py`** turns the rooms into walls with Shapely and cuts the doors and windows. It also checks every plan again without the solver, so a modelling mistake can't slip through.
4. **`draw.py`** writes the DXF with ezdxf and draws the PDF from that same file.

If a brief can't be met, it stops and names the floor instead of drawing a broken plan.

| Layer | Contents |
|---|---|
| `A-WALL` | Walls, with openings cut out |
| `A-DOOR`, `A-WINDOW` | Door leaves and swings, windows |
| `A-CORE` | Stairs and lift |
| `A-TEXT`, `A-DIMS` | Room names and sizes, overall dimensions |
| `A-PLOT`, `A-SETBACK` | Plot boundary, setback line |

## Limits

- Rooms are rectangles, and so is each floor's footprint.
- Room sizes in the example are made up. They don't come from a building code, and nobody qualified has reviewed the plans.
- Room areas are measured to wall centre lines.
- Sizes and positions must be multiples of 0.5 m.
- The main door goes into the hall if it reaches the street side, otherwise into the widest street-side room.
- The stairs are a symbol, not a calculated staircase.
- Two runs of the same brief can give different valid plans, because the solver stops on a time limit.

Built with AI tools, then run and reviewed. MIT licence.
