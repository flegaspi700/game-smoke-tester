"""S1.7.2 offline replay check: does a per-game hint change what the model does at a marker?

Sends saved South of Midnight frames from a real run (runs/20261125-135155/)
to the real model twice each: with the prompt the agent sent then, and with
the same prompt plus the game's hint. Each call gets what the agent knew at
that step: its previous RECENT_STEPS steps and its notes so far. Prints the
replies side by side and writes them to runs/s172/replay.md. Costs money:
12 calls, about $0.05.

Run from the repo root:
  $env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.7.2-replay/replay.py
The app never imports this.
"""

import json
import sys
from pathlib import Path

from PIL import Image

from game_smoke_tester.controller import Action
from game_smoke_tester.vision import (
    RECENT_STEPS,
    Step,
    cost_usd,
    gemini_caller,
    jpeg_bytes,
    parse_reply,
    prompt_for,
)

RUN = Path("runs/20261125-135155/1-south-of-midnight")
FRAMES = {  # screenshot: what's on it
    "step_0015.jpg": "picture-frame circle, close, no prompt (it pressed A)",
    "step_0016.jpg": "picture-frame circle, after A did nothing",
    "step_0017.jpg": "picture-frame circle, no prompt (it pressed X)",
    "step_0018.jpg": "picture-frame circle centred, no prompt (it pressed Y)",
    "step_0026.jpg": "control: 'Y Inspect' prompt showing by the armchair",
    "step_0052.jpg": "kitchen circle seen from a distance",
}
HINT = (
    "Objectives show as a white circle. Walk to one until a button prompt "
    "(such as Y) appears, then press that button. Don't press buttons at a circle "
    "until a prompt shows."
)


def with_hint(prompt: str) -> str:
    """The same prompt with the game's hint after the goal line (S1.7.1 will do this for real)."""
    goal, rest = prompt.split("\n", 1)
    return f"{goal}\nHint for this game: {HINT}\n{rest}"


def describe(action: Action) -> str:
    fields = {k: v for k, v in vars(action).items() if v is not None and k != "kind"}
    return action.kind + (" " + " ".join(str(v) for v in fields.values()) if fields else "")


def main() -> int:
    lines = [json.loads(line) for line in (RUN / "run_log.jsonl").open(encoding="utf-8")]
    steps = [line for line in lines if line["type"] == "step"]
    call = gemini_caller()
    out = Path("runs/s172")
    out.mkdir(parents=True, exist_ok=True)
    rows, total = [], 0.0
    for screenshot, what in FRAMES.items():
        index = next(i for i, s in enumerate(steps) if s["screenshot_file"] == screenshot)
        recent = [
            Step(s["screen_type"], Action(**s["action"]), s["reason"])
            for s in steps[max(0, index - RECENT_STEPS) : index]
        ]
        notes = [s["note"] for s in steps[:index] if s.get("note")]
        image = jpeg_bytes(Image.open(RUN / screenshot))
        base = prompt_for("play", recent, notes)
        replies = {}
        for label, prompt in (("without hint", base), ("with hint", with_hint(base))):
            reply = call(image, prompt)
            total += cost_usd(reply)
            try:
                action, reason, _, _ = parse_reply(reply.text)
                replies[label] = f"{describe(action)}: {reason}"
            except ValueError as error:
                replies[label] = f"unusable reply: {error}"
        then = f"{describe(Action(**steps[index]['action']))}"
        print(f"\n{screenshot} ({what}); the run did: {then}", flush=True)
        for label, text in replies.items():
            print(f"  {label:13s} {text}", flush=True)
        rows.append((screenshot, what, then, replies["without hint"], replies["with hint"]))
    print(f"\n{len(FRAMES) * 2} calls, ${total:.3f}", flush=True)
    table = [
        "| Frame | What's on it | The run did | Without hint | With hint |",
        "|---|---|---|---|---|",
        *["| " + " | ".join(cell.replace("|", "/") for cell in row) + " |" for row in rows],
        "",
        f"{len(FRAMES) * 2} calls, ${total:.3f}. Hint: {HINT}",
    ]
    (out / "replay.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
