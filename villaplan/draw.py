"""One DXF per villa, floors side by side, in metres, with a layer per kind of element. The PDF is drawn from the same DXF."""
import ezdxf
from ezdxf import units as dxf_units
from ezdxf.enums import TextEntityAlignment
from shapely import affinity

from .brief import Brief
from .geometry import build
from .solve import Placed

LAYERS = {"A-WALL": 7, "A-DOOR": 30, "A-WINDOW": 140, "A-CORE": 1, "A-TEXT": 3, "A-DIMS": 8,
          "A-SETBACK": 6, "A-PLOT": 9}


def write(brief: Brief, layout: dict[str, list[Placed]], path) -> None:
    doc = ezdxf.new("R2018", setup=True)
    doc.units = dxf_units.M
    for name, colour in LAYERS.items():
        doc.layers.add(name, color=colour)
    doc.layers.get("A-SETBACK").dxf.linetype = "DASHED"
    msp = doc.modelspace()
    for i, floor in enumerate(brief.floors):
        x0 = i * (brief.plot_width + 6)
        # the footprint sits against the front setback; upper floors keep the same corner, so the core lines up
        ox, oy = x0 + brief.side, brief.front
        _outline(msp, [(x0, 0), (x0 + brief.plot_width, 0), (x0 + brief.plot_width, brief.plot_depth), (x0, brief.plot_depth)], "A-PLOT")
        _outline(msp, [(ox, oy), (x0 + brief.plot_width - brief.side, oy),
                       (x0 + brief.plot_width - brief.side, brief.plot_depth - brief.rear), (ox, brief.plot_depth - brief.rear)], "A-SETBACK")
        g = build(layout[floor.name], entrance=i == 0)
        move = lambda s: affinity.translate(s, ox, oy)
        walls = move(g["walls"])
        for poly in getattr(walls, "geoms", [walls]):
            for ring in (poly.exterior, *poly.interiors):
                _outline(msp, ring.coords[:-1], "A-WALL")
        for d in g["doors"]:
            _door(msp, move(d))
        for w in g["windows"]:
            msp.add_line(*move(w).coords, dxfattribs={"layer": "A-WINDOW"})
        for p in layout[floor.name]:
            _label(msp, p, ox, oy)
        _text(msp, f"{floor.name}  {floor.width * floor.depth:.0f} m2", x0 + brief.plot_width / 2, -1.6, 0.6)
        for base, a, b, angle in (((ox, oy - 0.8), (ox, oy), (ox + floor.width, oy), 0),
                                  ((ox - 0.8, oy), (ox, oy), (ox, oy + floor.depth), 90)):
            msp.add_linear_dim(base=base, p1=a, p2=b, angle=angle, dimstyle="EZ_M_100_H25_CM",
                               override={"dimtxt": 0.3, "dimlfac": 1, "dimdec": 2}, dxfattribs={"layer": "A-DIMS"}).render()
    doc.saveas(path)


def to_pdf(dxf_path, pdf_path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    doc = ezdxf.readfile(dxf_path)
    fig = plt.figure(figsize=(16.54, 11.69))  # A3 landscape
    ax = fig.add_axes((0.02, 0.02, 0.96, 0.96))
    Frontend(RenderContext(doc), MatplotlibBackend(ax),
             config=Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)).draw_layout(doc.modelspace())
    fig.savefig(pdf_path)
    if str(pdf_path).endswith(".pdf"):
        fig.savefig(str(pdf_path)[:-4] + ".png", dpi=110)
    plt.close(fig)


def _outline(msp, points, layer):
    msp.add_lwpolyline(points, close=True, dxfattribs={"layer": layer})


def _door(msp, line):
    (x1, y1), (x2, y2) = sorted(line.coords)  # hinge at the lower or left end, so the leaf closes over the opening
    r = line.length
    horizontal = abs(y1 - y2) < 1e-6
    tip = (x1, y1 + r) if horizontal else (x1 + r, y1)
    msp.add_line((x1, y1), tip, dxfattribs={"layer": "A-DOOR"})
    msp.add_arc((x1, y1), r, 0, 90, dxfattribs={"layer": "A-DOOR"})


def _label(msp, p, ox, oy):
    x, y = ox + p.x + p.w / 2, oy + p.y + p.d / 2
    if p.name == "Core":
        x0, y0 = ox + p.x, oy + p.y
        for k in range(1, int(p.d / 0.3)):
            msp.add_line((x0 + 0.1, y0 + k * 0.3), (x0 + p.w * 0.55, y0 + k * 0.3), dxfattribs={"layer": "A-CORE"})
        _outline(msp, [(x0 + p.w * 0.6, y0 + 0.2), (x0 + p.w - 0.2, y0 + 0.2), (x0 + p.w - 0.2, y0 + 1.8), (x0 + p.w * 0.6, y0 + 1.8)], "A-CORE")
        return
    _text(msp, p.name, x, y + 0.2, 0.3)
    _text(msp, f"{p.w:.1f} x {p.d:.1f}  {p.area:.0f} m2", x, y - 0.3, 0.2)


def _text(msp, text, x, y, height):
    msp.add_text(text, height=height, dxfattribs={"layer": "A-TEXT"}).set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)
