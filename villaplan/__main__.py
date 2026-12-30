import argparse
import sys
import time
from pathlib import Path

from .brief import load_brief
from .draw import to_pdf, write
from .geometry import problems
from .solve import NoLayout, solve_villa


def main() -> int:
    a = argparse.ArgumentParser(prog="villaplan")
    a.add_argument("brief")
    a.add_argument("--out", default="out")
    a.add_argument("--seconds", type=float, default=20, help="solver limit per floor")
    a.add_argument("--seed", type=int, default=1)
    args = a.parse_args()
    brief = load_brief(args.brief)
    t = time.time()
    try:
        layout = solve_villa(brief, args.seconds, args.seed)
    except NoLayout as e:
        print(f"No layout. {e}", file=sys.stderr)
        return 1
    bad = [f"{f.name}: {p}" for f in brief.floors for p in problems(layout[f.name], f.width, f.depth)]
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write(brief, layout, out / "villa.dxf")
    to_pdf(out / "villa.dxf", out / "villa.pdf")
    print(f"{len(brief.floors)} floors in {time.time() - t:.1f} s -> {out / 'villa.dxf'}, {out / 'villa.pdf'}")
    return 0


sys.exit(main())
