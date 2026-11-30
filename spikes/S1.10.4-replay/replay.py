"""S1.10.4 AC1: replay saved Silksong frames with the new instructions (move and move plans).

Sends 9 frames where Hornet faced a ledge or wall she couldn't get past to
the agent's model (vision.MODEL, gemini-4-hydrogen) with the current
instructions, each with what the agent had at that step: the "play" goal,
Silksong's play hint from games.toml, its notes, its kept target and its
previous RECENT_STEPS steps. Prints each reply's action and any plan ("then")
next to what the run did, and writes runs/s1104/replay.md for the owner to
judge whether combined actions and plans are used sensibly.

Costs money: 9 calls, about $0.05. Run from the repo root:
  $env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.10.4-replay/replay.py
The app never imports this.
"""

import json
import sys
from pathlib import Path

from PIL import Image

from game_smoke_tester.config import load_config
from game_smoke_tester.controller import Action
from game_smoke_tester.vision import (
    RECENT_STEPS,
    Step,
    cost_usd,
    describe,
    gemini_caller,
    jpeg_bytes,
    parse_plan,
    parse_reply,
    prompt_for,
)

GAME = "Hollow Knight: Silksong"
FOLDER = "2-hollow-knight-silksong"
FRAMES = [  # (run, screenshot, what's on it / what went wrong in the run)
    ("20261130-140319", "step_0006.jpg", "at the right wall, blocked"),
    ("20261130-140319", "step_0009.jpg", "a ledge blocking the way left"),
    ("20261130-140319", "step_0011.jpg", "hit the side of the ledge, not the top"),
    ("20261130-140319", "step_0013.jpg", "stuck against the ledge"),
    ("20261130-140319", "step_0023.jpg", "running into the mossy mound"),
    ("20261130-145601", "step_0016.jpg", "running at a raised mossy ledge"),
    ("20261130-145601", "step_0018.jpg", "into the elevated ledge, held A"),
    ("20261130-145601", "step_0021.jpg", "at the ledge, needs a high jump"),
    ("20261126-102003", "step_0028.jpg", "facing left against a mossy ledge"),
]


def situation(folder: Path, screenshot: str, hint: str | None):
    """The "play" prompt the agent had at that screenshot, and what the run did there."""
    lines = [json.loads(line) for line in (folder / "run_log.jsonl").open(encoding="utf-8")]
    steps = [line for line in lines if line["type"] == "step"]
    index = next(i for i, s in enumerate(steps) if s.get("screenshot_file") == screenshot)
    recent = [
        Step(s["screen_type"], Action(**s["action"]), s["reason"])
        for s in steps[max(0, index - RECENT_STEPS) : index]
    ]
    notes = [s["note"] for s in steps[:index] if s.get("note")]
    prompt = prompt_for("play", recent, notes, hint, steps[index].get("target"))
    return prompt, describe(Action(**steps[index]["action"]))


def main() -> int:
    hint = next(g.play_hint for g in load_config(Path("games.toml")).games if g.name == GAME)
    call = gemini_caller()
    rows, total = [], 0.0
    for run, screenshot, what in FRAMES:
        folder = Path("runs") / run / FOLDER
        prompt, then_run = situation(folder, screenshot, hint)
        reply = call(jpeg_bytes(Image.open(folder / screenshot)), prompt)
        total += cost_usd(reply)
        try:
            action, reason, _, _ = parse_reply(reply.text)
            then, dropped = parse_plan(reply.text, action)
            plan = ", then ".join(describe(a) for a in (action, *then))
            text = f"{plan}: {reason}" + (f" (dropped: {dropped})" if dropped else "")
        except ValueError as error:
            text = f"unusable reply: {error}"
        print(f"\n{run}/{screenshot}: {what}; the run did {then_run}\n  now: {text}", flush=True)
        rows.append((f"{run}/{screenshot}", what, then_run, text))
    table = [
        "| Frame | What's on it | The run did | With move and plans |",
        "|---|---|---|---|",
        *["| " + " | ".join(c.replace("|", "/") for c in row) + " |" for row in rows],
        "",
        f"{len(FRAMES)} calls, ${total:.3f}.",
    ]
    out = Path("runs/s1104")
    out.mkdir(parents=True, exist_ok=True)
    (out / "replay.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    print(f"\n{len(FRAMES)} calls, ${total:.3f}. Written to {out / 'replay.md'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
