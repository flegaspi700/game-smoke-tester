"""Integration tests for game_smoke_tester.report: building report.html from a run folder.

Each test copies tests/data/sample_run/ (made by make_sample_run.py) to a
temporary folder, optionally changes it, builds the report and checks the
HTML. Built for S3.2.2 and S3.2.3.
"""

import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

import pytest

from game_smoke_tester.report import REPORT_FILE, build_report, main

SAMPLE = Path(__file__).parent / "data" / "sample_run"


class Links(HTMLParser):
    """Collects every src and href in a page."""

    def __init__(self):
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.links += [value for name, value in attrs if name in ("src", "href") and value]


def copy_sample(tmp_path, edit=None) -> Path:
    """A copy of the sample run; edit(lines) may change the game's run log lines."""
    run = tmp_path / "run"
    shutil.copytree(SAMPLE, run)
    if edit:
        log = run / "1-sample-game" / "run_log.jsonl"
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        lines = edit(lines)
        log.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    return run


def build(run: Path) -> str:
    path = build_report(run)
    assert path == run / REPORT_FILE
    return path.read_text(encoding="utf-8")


def text_of(html: str) -> str:
    """The page's visible text, tags removed and spaces collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


# --- S3.2.2 AC1: everything about the game, working offline from the folder ---


def test_report_shows_the_game_verdict_facts_fps_cost_issues_and_video(tmp_path):
    """S3.2.2 AC1"""
    run = copy_sample(tmp_path)

    html = build(run)
    text = text_of(html)

    assert "Sample game" in text
    assert "Fail" in text and "hang at 0:01 for 1.2 s" in text
    assert "Time to gameplay 0:01" in text and "Play time 0:02" in text
    assert "Average FPS 43.7" in text and "1% low 27.5" in text and "Stutters 1" in text
    assert "<svg" in html and 'role="img"' in html
    assert "$0.006" in text and "2 model calls" in text
    assert re.search(r'<button[^>]*data-seek="1.5"[^>]*>.*?hang', html, re.S)
    assert re.search(r'<button[^>]*data-seek="2.2"[^>]*>.*?stutter', html, re.S)
    assert '<video src="1-sample-game/video.mp4"' in html


def test_report_works_offline_from_the_folder(tmp_path):
    """S3.2.2 AC1 (offline: every link is relative and exists; nothing from the network)"""
    run = copy_sample(tmp_path)

    html = build(run)
    parser = Links()
    parser.feed(html)

    assert "http://" not in html and "https://" not in html
    assert parser.links, "the report should link the video"
    for link in parser.links:
        assert not link.startswith(("/", "file:")), link
        assert (run / link).exists(), link


def test_text_from_the_run_log_is_escaped(tmp_path):
    """S3.2.2 AC1 (edge: an error message or game name holding HTML stays text; step
    reasons are covered in S3.2.3's tests)"""

    def poison(lines):
        lines[0]["game"] = "<b>Bold</b> game"
        lines[-1]["error"] = "<script>alert('x')</script>"
        return lines

    html = build(copy_sample(tmp_path, poison))

    assert "<script>alert" not in html and "&lt;script&gt;alert" in html
    assert "<b>Bold</b>" not in html and "&lt;b&gt;Bold&lt;/b&gt;" in html


def test_rebuild_command_writes_the_report_or_names_a_missing_folder(tmp_path, capsys):
    """S3.2.2 AC1 (the rebuild command: python -m game_smoke_tester.report <run folder>)"""
    run = copy_sample(tmp_path)

    assert main([str(run)]) == 0 and (run / REPORT_FILE).exists()
    assert main([str(tmp_path / "nope")]) == 1
    assert "nope" in capsys.readouterr().err


# --- S3.2.2 AC3: missing video or FPS shows "not recorded" and why ---


def test_missing_video_shows_not_recorded_with_the_reason(tmp_path):
    """S3.2.2 AC3 (the recorder said why)"""

    def no_video(lines):
        del lines[-1]["video"]
        lines[-1]["video_not_recorded"] = "ffmpeg not found: no binary"
        return lines

    run = copy_sample(tmp_path, no_video)
    (run / "1-sample-game" / "video.mp4").unlink()

    text = text_of(build(run))

    assert "Video not recorded: ffmpeg not found: no binary" in text


def test_deleted_video_file_shows_not_recorded(tmp_path):
    """S3.2.2 AC3 (edge: the log names a video that isn't there)"""
    run = copy_sample(tmp_path)
    (run / "1-sample-game" / "video.mp4").unlink()

    html = build(run)

    assert "Video not recorded: video.mp4 is missing" in text_of(html)
    assert "<video" not in html


@pytest.mark.parametrize(
    ("reason", "shown"),
    [(None, "no frame-time data in the run log"), ("PresentMon not found", "PresentMon not found")],
)
def test_missing_fps_shows_not_recorded_with_the_reason(tmp_path, reason, shown):
    """S3.2.2 AC3 (no FPS lines or summary; with or without a reason)"""

    def no_fps(lines):
        lines = [line for line in lines if line["type"] != "fps"]
        del lines[-1]["fps"]
        if reason:
            lines[-1]["fps_not_recorded"] = reason
        return lines

    html = build(copy_sample(tmp_path, no_fps))

    assert f"FPS not recorded: {shown}" in text_of(html)
    assert "<svg" not in html


@pytest.mark.parametrize(
    ("edit", "shown"),
    [
        (lambda lines: lines[:-1], "run incomplete"),
        (lambda lines: [], "run incomplete"),
    ],
    ids=["no result line", "empty run log"],
)
def test_unfinished_run_log_still_builds_a_report(tmp_path, edit, shown):
    """S3.2.2 AC3 (edge: a run cut short)"""
    text = text_of(build(copy_sample(tmp_path, edit)))

    assert "Inconclusive" in text and shown in text


def test_game_folder_without_a_run_log_still_builds_a_report(tmp_path):
    """S3.2.2 AC3 (edge: the run log is gone altogether)"""
    run = copy_sample(tmp_path)
    (run / "1-sample-game" / "run_log.jsonl").unlink()

    text = text_of(build(run))

    assert "1-sample-game" in text and "run incomplete" in text
