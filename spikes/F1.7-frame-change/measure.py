"""F1.7 design research: how much does the screen change between agent steps?

Throwaway spike (the app never imports it). For the stuck rule (S1.7.4) the
design needs a threshold for "the screen barely changes" between one step's
screenshot and the next. This measures it on saved runs, with no model calls:
each pair of consecutive "gameplay" screenshots is shrunk to grey 128 x 80
(shrinking smooths out JPEG noise), and the share of pixels whose brightness
moved by more than TOLERANCE is reported.

Run from the repo root:
    uv run python spikes/F1.7-frame-change/measure.py
Writes runs/f17-frame-change/measure.md and prints the same.
"""

import json
from pathlib import Path

from PIL import Image, ImageChops

SIZE = (128, 80)
TOLERANCES = (16, 32)  # out of 255
RUNS = [
    Path("runs/20261125-135155/1-south-of-midnight"),  # stuck at the circle, steps 15-18
    Path("runs/20261126-102003/1-south-of-midnight"),
    Path("runs/20261126-102003/2-hollow-knight-silksong"),  # pushing the right wall
    Path("runs/20261126-102003/3-hi-fi-rush"),
    Path("runs/20261126-102003/4-vampire-survivors"),
    Path("runs/20261126-102003/5-indiana-jones-and-the-great-circle"),
]
OUT = Path("runs/f17-frame-change/measure.md")


def small_grey(path: Path) -> Image.Image:
    return Image.open(path).convert("L").resize(SIZE, Image.Resampling.BILINEAR)


def changed_share(a: Image.Image, b: Image.Image, tolerance: int) -> float:
    """Share of pixels (0-1) whose brightness differs by more than tolerance."""
    diff = ImageChops.difference(a, b)
    histogram = diff.histogram()
    return sum(histogram[tolerance + 1 :]) / (SIZE[0] * SIZE[1])


def describe(action: dict) -> str:
    kind = action.get("kind")
    detail = action.get("button") or action.get("direction") or ""
    return f"{kind} {detail}".strip()


def measure(folder: Path) -> list[str]:
    steps = [
        line
        for line in map(json.loads, (folder / "run_log.jsonl").open(encoding="utf-8"))
        if line["type"] == "step" and line.get("screenshot_file")
    ]
    rows = [f"### {folder.parent.name}/{folder.name}", ""]
    columns = " | ".join(f">{t}" for t in TOLERANCES)
    rows.append(f"| Step | at s | Action before | {columns} | Reason (before) |")
    rows.append("|---|---|---|" + "---|" * len(TOLERANCES) + "---|")
    shares: list[float] = []
    for before, after in zip(steps, steps[1:], strict=False):
        if before["screen_type"] != "gameplay" or after["screen_type"] != "gameplay":
            continue
        a = small_grey(folder / before["screenshot_file"])
        b = small_grey(folder / after["screenshot_file"])
        values = [changed_share(a, b, t) for t in TOLERANCES]
        shares.append(values[0])
        number = int(after["screenshot_file"][5:9])
        cells = " | ".join(f"{v:.1%}" for v in values)
        rows.append(
            f"| {number} | {after['at_s']:.0f} | {describe(before['action'])} | {cells} | "
            f"{before['reason'][:70]} |"
        )
    if shares:
        ordered = sorted(shares)
        pick = lambda q: ordered[min(len(ordered) - 1, int(q * len(ordered)))]  # noqa: E731
        rows += [
            "",
            f"Pairs: {len(shares)}. At >{TOLERANCES[0]}: min {ordered[0]:.1%}, "
            f"10th pct {pick(0.1):.1%}, median {pick(0.5):.1%}, max {ordered[-1]:.1%}.",
        ]
    return rows + [""]


def main() -> None:
    lines = ["# F1.7 frame change between steps", ""]
    for folder in RUNS:
        lines += measure(folder)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
