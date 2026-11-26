"""S1.7.6 offline replay check: does the "walk around" guidance change what the model does?

Sends saved South of Midnight frames from the two S1.7.5 runs to the real
model twice each: with the play instructions as they are now, and with the
S1.7.6 guidance taken out. Each call gets what the agent had at that step:
the game's hint for that run, its kept target, its notes and its previous
RECENT_STEPS steps. Prints the replies side by side and writes them to
runs/s176/replay.md. Costs money: 12 calls, about $0.05.

Run from the repo root:
  $env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.7.6-replay/replay.py
The app never imports this.
"""

import json
import sys
from pathlib import Path

from PIL import Image

from game_smoke_tester import vision
from game_smoke_tester.controller import Action
from game_smoke_tester.vision import (
    RECENT_STEPS,
    Step,
    cost_usd,
    describe,
    gemini_caller,
    jpeg_bytes,
    parse_reply,
    prompt_for,
)

GUIDANCE = """\
  If something blocks the straight line to your target (a counter,
  furniture, a wall), don't push into it: walk around it along the open
  floor, on the side with the clearer path, then head for the target again.
"""
OLD_HINT = (  # the hint of the first S1.7.5 run (S1.7.2's)
    "Objectives show as a white circle. Walk to one until a button prompt "
    "(such as Y) appears, then press that button. Don't press buttons at a circle "
    "until a prompt shows."
)
NEW_HINT = (  # the hint of the second S1.7.5 run (the owner's rules)
    "Objectives show as a white circle. When several show, pick the one you saw first; "
    "if unsure, the nearest; then the one on the left. Walk Hazel right up to it, really "
    "close: only then does a button prompt (such as Y) appear. Then press that button. "
    "Don't press buttons at a circle until a prompt shows."
)
SECOND = Path("runs/20261126-121719/1-south-of-midnight")
FIRST = Path("runs/20261126-114657/1-south-of-midnight")
FRAMES = [  # (run folder, its hint, screenshot, what's on it)
    (SECOND, NEW_HINT, "step_0027.jpg", "control: circle across the room, open floor"),
    (SECOND, NEW_HINT, "step_0029.jpg", "counter between Hazel and the circle"),
    (SECOND, NEW_HINT, "step_0030.jpg", "counter in the way, open floor to the left"),
    (SECOND, NEW_HINT, "step_0031.jpg", "right in front of the counter"),
    (FIRST, OLD_HINT, "step_0020.jpg", "control: circle above the counter, at the counter"),
    (FIRST, OLD_HINT, "step_0024.jpg", "control: circle on the wall above the counter"),
]


def callers():
    """(with guidance, without guidance): two Gemini callers differing only in the instruction."""
    assert vision.SYSTEM_INSTRUCTION.count(GUIDANCE) == 1, "guidance text not found"
    with_guidance = gemini_caller()
    saved = vision.SYSTEM_INSTRUCTION
    vision.SYSTEM_INSTRUCTION = saved.replace(GUIDANCE, "")
    try:
        without_guidance = gemini_caller()
    finally:
        vision.SYSTEM_INSTRUCTION = saved
    return with_guidance, without_guidance


def main() -> int:
    with_guidance, without_guidance = callers()
    out = Path("runs/s176")
    out.mkdir(parents=True, exist_ok=True)
    rows, total = [], 0.0
    for run, hint, screenshot, what in FRAMES:
        lines = [json.loads(line) for line in (run / "run_log.jsonl").open(encoding="utf-8")]
        steps = [line for line in lines if line["type"] == "step"]
        index = next(i for i, s in enumerate(steps) if s["screenshot_file"] == screenshot)
        recent = [
            Step(s["screen_type"], Action(**s["action"]), s["reason"])
            for s in steps[max(0, index - RECENT_STEPS) : index]
        ]
        notes = [s["note"] for s in steps[:index] if s.get("note")]
        prompt = prompt_for("play", recent, notes, hint, steps[index].get("target"))
        image = jpeg_bytes(Image.open(run / screenshot))
        replies = {}
        for label, call in (("without", without_guidance), ("with", with_guidance)):
            reply = call(image, prompt)
            total += cost_usd(reply)
            try:
                action, reason, _, _ = parse_reply(reply.text)
                replies[label] = f"{describe(action)}: {reason}"
            except ValueError as error:
                replies[label] = f"unusable reply: {error}"
        then = describe(Action(**steps[index]["action"]))
        name = f"{run.parent.name}/{screenshot}"
        print(f"\n{name} ({what}); the run did: {then}", flush=True)
        for label, text in replies.items():
            print(f"  {label:8s} {text}", flush=True)
        rows.append((name, what, then, replies["without"], replies["with"]))
    print(f"\n{len(FRAMES) * 2} calls, ${total:.3f}", flush=True)
    table = [
        "| Frame | What's on it | The run did | Without guidance | With guidance |",
        "|---|---|---|---|---|",
        *["| " + " | ".join(cell.replace("|", "/") for cell in row) + " |" for row in rows],
        "",
        f"{len(FRAMES) * 2} calls, ${total:.3f}.",
    ]
    (out / "replay.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
