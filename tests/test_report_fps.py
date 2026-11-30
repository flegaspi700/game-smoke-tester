"""Unit tests for jumping the video from the FPS chart and table in game_smoke_tester.report
(S3.4.3)."""

import json
import re
from pathlib import Path

from game_smoke_tester.report import GameReport, Verdict, build_report, fps_part


def fps_line(at_s: float, fps: float) -> dict:
    return {"type": "fps", "at_s": at_s, "fps": fps, "worst_frame_ms": 20.0}


def game_with_fps(seconds: int) -> GameReport:
    lines = [fps_line(float(at), 60 - at % 7) for at in range(1, seconds + 1)]
    lines.append({"type": "result", "outcome": "played", "fps": {"average": 58, "low_1pct": 41}})
    return GameReport(Path("1-game"), lines, Verdict("Pass", "x"))


def table_rows(html: str) -> list[str]:
    body = re.search(r"<tbody>(.*?)</tbody>", html, re.S).group(1)
    return re.findall(r"<tr>(.*?)</tr>", body, re.S)


# --- S3.4.3 AC1: with a video, each second in the FPS table jumps the video there ---


def test_each_second_in_the_fps_table_is_a_button_that_jumps_the_video():
    """S3.4.3 AC1"""
    html = fps_part(game_with_fps(3), "video-1")

    rows = table_rows(html)
    assert len(rows) == 3
    for at, row in zip((1, 2, 3), rows, strict=True):
        button = re.search(r"<button[^>]*>(.*?)</button>", row, re.S)
        assert button, row
        assert 'type="button"' in button.group(0)
        assert 'data-video="video-1"' in button.group(0)
        assert f'data-seek="{at}"' in button.group(0)
        assert button.group(1) == f"0:0{at}"


def test_the_chart_can_be_clicked_to_jump_the_video():
    """S3.4.3 AC1 (the chart carries what its click needs: the video, the time span and the
    plot's edges)"""
    html = fps_part(game_with_fps(3), "video-1")

    svg = re.search(r"<svg[^>]*>", html).group(0)
    assert 'data-video="video-1"' in svg
    assert 'data-last-s="3"' in svg
    assert 'data-plot-left="32"' in svg and 'data-plot-width="576"' in svg


def test_a_full_session_of_fps_seconds_each_get_a_button():
    """S3.4.3 AC1 (largest realistic input: a 5-minute session)"""
    html = fps_part(game_with_fps(300), "video-1")

    assert len(table_rows(html)) == 300
    assert html.count('data-video="video-1" data-seek=') == 300


# --- S3.4.3 AC2: without a video, no jump buttons ---


def test_without_a_video_there_are_no_jump_buttons():
    """S3.4.3 AC2"""
    html = fps_part(game_with_fps(3), None)

    assert "<button" not in html and "data-seek" not in html and "data-video" not in html
    assert len(table_rows(html)) == 3


def test_without_fps_lines_there_is_nothing_to_jump_from():
    """S3.4.3 AC2 (edge: a video but no FPS lines; only the summary)"""
    game = GameReport(
        Path("1-game"),
        [{"type": "result", "outcome": "played", "fps": {"average": 58, "low_1pct": 41}}],
        Verdict("Pass", "x"),
    )

    html = fps_part(game, "video-1")

    assert "<svg" not in html and "data-seek" not in html


# --- B11: each game's chart has its own ids ---


def test_every_id_in_a_multi_game_report_is_unique(tmp_path):
    """B11 (each FPS chart's title and description ids were the same in every game)"""
    for number in (1, 2):
        folder = tmp_path / f"{number}-game-{number}"
        folder.mkdir()
        lines = [
            {"type": "meta", "game": f"Game {number}", "start_time": "2026-11-30T10:00:00+08:00"},
            fps_line(1.0, 60),
            fps_line(2.0, 55),
            {"type": "result", "outcome": "played", "calls": 1, "spent_usd": 0.01},
        ]
        text = "".join(json.dumps(line) + "\n" for line in lines)
        (folder / "run_log.jsonl").write_text(text, encoding="utf-8")

    html = build_report(tmp_path).read_text(encoding="utf-8")
    ids = re.findall(r'\sid="([^"]+)"', html)

    assert len(ids) == len(set(ids)), sorted(ids)
    for labelled_by in re.findall(r'aria-labelledby="([^"]+)"', html):
        for target in labelled_by.split():
            assert target in ids, target
