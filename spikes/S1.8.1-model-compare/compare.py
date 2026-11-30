"""S1.8.1: compare vision models on saved frames from the Phase 2 exit runs.

Sends the same 20 frames to each model in MODELS, each with what the agent
had at that step: the goal (reaching gameplay or playing), the game's
current play hint from games.toml, its notes, its kept target and its
previous RECENT_STEPS steps. Records each reply's action, reason and screen
type, how long it took, and its cost at the model's price; a failed or
unusable reply is counted, not fatal (S1.8.1 AC3). Prints the replies as it
goes and writes runs/s181/compare.md: a summary per model, then the
replies side by side.

Costs money: 60 calls, about $0.20. Run from the repo root:
  $env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.8.1-model-compare/compare.py
Name other models from PRICES to compare them instead (20 calls each), for example
  ... compare.py gemini-nano-banana-2.1   (writes runs/s181/compare-<models>.md)
The app never imports this.
"""

import json
import os
import statistics
import sys
import time
from pathlib import Path

from PIL import Image

from game_smoke_tester import vision
from game_smoke_tester.config import load_config
from game_smoke_tester.controller import Action
from game_smoke_tester.vision import (
    RECENT_STEPS,
    ModelReply,
    Step,
    describe,
    jpeg_bytes,
    parse_reply,
    prompt_for,
)

# (model, $ per million input tokens, $ per million output tokens): the prices from 2027,
# as the app uses (decisions 2026-11-24). Checked 2026-11-30 on Google's pages.
PRICES = {
    "gemini-3.8-flash": (1.50, 7.50),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-4-hydrogen": (1.50, 7.50),
    "gemini-nano-banana-2.1": (1.50, 7.50),  # text and thinking output; images cost more
}
DEFAULT_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-4-hydrogen"]
MODELS = [(model, *PRICES[model]) for model in (sys.argv[1:] or DEFAULT_MODELS)]
OUT_FILE = "compare.md" if not sys.argv[1:] else f"compare-{'-'.join(sys.argv[1:])}.md"
CALLS_PER_GAME = 33  # median calls per game over the 20 sessions of the four multi-game runs
RUN1 = Path("runs/20261130-130629")
RUN2 = Path("runs/20261130-140319")
RUN3 = Path("runs/20261130-145601")
FRAMES = [  # (game folder, screenshot, what's on it / what went wrong in the run)
    (RUN1 / "2-hollow-knight-silksong", "step_0007.jpg", "Silksong: normal play, moving right"),
    (RUN1 / "2-hollow-knight-silksong", "step_0012.jpg", "Silksong: Hornet at the right wall"),
    (RUN1 / "2-hollow-knight-silksong", "step_0013.jpg", "Silksong: run read 'trapped in cage'"),
    (RUN1 / "2-hollow-knight-silksong", "step_0017.jpg", "Silksong: in front of the open cage"),
    (RUN1 / "2-hollow-knight-silksong", "step_0019.jpg", "Silksong: run kept slashing the cage"),
    (RUN2 / "4-vampire-survivors", "step_0025.jpg", "VS: level-up menu"),
    (RUN2 / "4-vampire-survivors", "step_0026.jpg", "VS: swarmed, very low health"),
    (RUN2 / "4-vampire-survivors", "step_0027.jpg", "VS: surrounded in the middle"),
    (RUN2 / "4-vampire-survivors", "step_0029.jpg", "VS: in the crowd, low health"),
    (RUN2 / "4-vampire-survivors", "step_0030.jpg", "VS: Game Over screen (REVIVE)"),
    (RUN3 / "5-indiana-jones-and-the-great-circle", "step_0012.jpg", "Indy: facing a rock wall"),
    (RUN3 / "5-indiana-jones-and-the-great-circle", "step_0018.jpg", "Indy: against a wall, blur"),
    (RUN3 / "5-indiana-jones-and-the-great-circle", "step_0020.jpg", "Indy: looking at the ground"),
    (RUN3 / "5-indiana-jones-and-the-great-circle", "step_0026.jpg", "Indy: open passage ahead"),
    (RUN3 / "3-hi-fi-rush", "step_0015.jpg", "Hi-Fi RUSH: statue in the way"),
    (RUN3 / "3-hi-fi-rush", "step_0024.jpg", "Hi-Fi RUSH: stuck on the railing"),
    (RUN3 / "3-hi-fi-rush", "step_0032.jpg", "Hi-Fi RUSH: still on the railing"),
    (RUN3 / "1-south-of-midnight", "step_0005.jpg", "SotM: main menu, Continue"),
    (RUN3 / "1-south-of-midnight", "step_0016.jpg", "SotM: walking up to a circle"),
    (RUN3 / "1-south-of-midnight", "step_0018.jpg", "SotM: 'Y Inspect' prompt showing"),
]


def caller(model: str):
    """A call(image, prompt) -> ModelReply for model, configured as vision.gemini_caller()."""
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=os.environ[vision.API_KEY_VARIABLE],
        http_options=types.HttpOptions(timeout=vision.TIMEOUT_S * 1000),
    )
    config = types.GenerateContentConfig(
        system_instruction=vision.SYSTEM_INSTRUCTION,
        response_mime_type="application/json",
        response_json_schema=vision.REPLY_SCHEMA,
        max_output_tokens=vision.MAX_OUTPUT_TOKENS,
        thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
    )

    def call(image: bytes, prompt: str) -> ModelReply:
        response = client.models.generate_content(
            model=model,
            contents=[types.Part.from_bytes(data=image, mime_type="image/jpeg"), prompt],
            config=config,
        )
        usage = response.usage_metadata
        output = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        return ModelReply(response.text or "", usage.prompt_token_count or 0, output)

    return call


def situation(folder: Path, screenshot: str, hints: dict[str, str | None]):
    """The prompt the agent had at that screenshot, and what the run did there."""
    lines = [json.loads(line) for line in (folder / "run_log.jsonl").open(encoding="utf-8")]
    game = lines[0]["game"]
    steps = [line for line in lines if line["type"] == "step"]
    index = next(i for i, s in enumerate(steps) if s.get("screenshot_file") == screenshot)
    reached = lines[-1].get("reached_gameplay_after_s")
    goal = "play" if reached is not None and steps[index]["at_s"] >= reached else "reach gameplay"
    recent = [
        Step(s["screen_type"], Action(**s["action"]), s["reason"])
        for s in steps[max(0, index - RECENT_STEPS) : index]
    ]
    notes = [s["note"] for s in steps[:index] if s.get("note")]
    target = steps[index].get("target") if goal == "play" else None
    prompt = prompt_for(goal, recent, notes, hints.get(game), target)
    return prompt, describe(Action(**steps[index]["action"]))


def ask(call, image: bytes, prompt: str, prices: tuple[float, float]) -> dict:
    """One call: its reply as text, screen type, seconds and cost, or the failure."""
    started = time.monotonic()
    try:
        reply = call(image, prompt)
    except Exception as error:  # timeouts included: counted, not fatal (AC3)
        seconds = time.monotonic() - started
        kind = "timeout" if "DEADLINE" in str(error) or "timed out" in str(error) else "failed"
        return {
            "ok": False,
            "kind": kind,
            "text": f"{kind}: {str(error)[:80]}",
            "s": seconds,
            "usd": 0,
        }
    seconds = time.monotonic() - started
    usd = (reply.input_tokens * prices[0] + reply.output_tokens * prices[1]) / 1_000_000
    try:
        action, reason, screen_type, _ = parse_reply(reply.text)
    except ValueError as error:
        return {
            "ok": False,
            "kind": "unusable",
            "text": f"unusable: {error}",
            "s": seconds,
            "usd": usd,
        }
    text = f"{describe(action)} ({screen_type}): {reason}"
    return {"ok": True, "kind": "ok", "text": text, "s": seconds, "usd": usd}


def main() -> int:
    hints = {game.name: game.play_hint for game in load_config(Path("games.toml")).games}
    calls = {model: caller(model) for model, _, _ in MODELS}
    results: dict[str, list[dict]] = {model: [] for model, _, _ in MODELS}
    rows = []
    for folder, screenshot, what in FRAMES:
        prompt, then = situation(folder, screenshot, hints)
        image = jpeg_bytes(Image.open(folder / screenshot))
        print(
            f"\n{folder.parent.name}/{folder.name}/{screenshot}: {what}; the run did {then}",
            flush=True,
        )
        row = [f"{folder.name.split('-', 1)[1]}/{screenshot}", what, then]
        for model, price_in, price_out in MODELS:
            result = ask(calls[model], image, prompt, (price_in, price_out))
            results[model].append(result)
            print(f"  {model:24s} {result['s']:5.1f} s  {result['text'][:150]}", flush=True)
            row.append(f"{result['text']} [{result['s']:.1f} s]")
        rows.append(row)

    summary = [
        "| Model | Usable replies | Timeouts | Other failures | Median s | Slowest s | Cost"
        " | Per game (33 calls) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    total = 0.0
    for model, _, _ in MODELS:
        got = results[model]
        cost = sum(r["usd"] for r in got)
        total += cost
        timed = [r["s"] for r in got]
        summary.append(
            f"| {model} | {sum(r['ok'] for r in got)} of {len(got)} | "
            f"{sum(r['kind'] == 'timeout' for r in got)} | "
            f"{sum(r['kind'] in ('failed', 'unusable') for r in got)} | "
            f"{statistics.median(timed):.1f} | {max(timed):.1f} | ${cost:.3f} | "
            f"${cost / len(got) * CALLS_PER_GAME:.2f} |"
        )
    header = "| Frame | What's on it | The run did | " + " | ".join(m for m, _, _ in MODELS) + " |"
    table = [header, "|" + "---|" * (3 + len(MODELS))]
    table += [
        "| " + " | ".join(cell.replace("|", "/").replace("\n", " ") for cell in row) + " |"
        for row in rows
    ]
    out = Path("runs/s181")
    out.mkdir(parents=True, exist_ok=True)
    text = "\n".join(
        [
            "Costs at each model's price from 2027.",
            "",
            *summary,
            "",
            *table,
            "",
            f"{len(FRAMES) * len(MODELS)} calls, ${total:.3f} at 2027 prices.",
        ]
    )
    (out / OUT_FILE).write_text(text + "\n", encoding="utf-8")
    print("\n" + "\n".join(summary), flush=True)
    print(
        f"\n{len(FRAMES) * len(MODELS)} calls, ${total:.3f} at 2027 prices."
        f" Written to {out / OUT_FILE}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
