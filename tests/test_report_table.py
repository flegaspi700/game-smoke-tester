"""Integration tests for the results table at the top of report.html (S3.3.1).

Each test writes a run folder of game folders with hand-made run logs
(the formats run_log.py writes), builds the report, and reads the table
back. Also B10's regression test (the run's spend is the sum of its games).
"""

import json
import re
import time
from html import unescape
from pathlib import Path

from game_smoke_tester.report import build_report, clock_time


def meta(game: str, start_time: str) -> dict:
    return {
        "type": "meta",
        "game": game,
        "settings": {},
        "versions": {"tester": "0.1.0"},
        "start_time": start_time,
    }


def result(outcome: str, spent_usd: float, **fields) -> dict:
    return {"type": "result", "outcome": outcome, "calls": 10, "spent_usd": spent_usd, **fields}


def issue(kind: str, at_s: float) -> dict:
    return {"type": "issue", "at_s": at_s, "kind": kind, "detail": {}}


def write_game(run: Path, number: int, lines: list[dict]) -> None:
    folder = run / f"{number}-game-{number}"
    folder.mkdir(parents=True)
    text = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    (folder / "run_log.jsonl").write_text(text, encoding="utf-8")


def text_of(html: str) -> str:
    """The text a reader sees: tags removed, entities decoded, spaces collapsed."""
    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip())


def table_of(html: str) -> str:
    found = re.search(r'<table class="results".*?</table>', html, re.S)
    assert found, "the report should have a results table"
    return found.group(0)


def rows_of(html: str) -> list[str]:
    """The text of each game row (the table body), in order."""
    body = re.search(r"<tbody>(.*?)</tbody>", table_of(html), re.S).group(1)
    return [text_of(row) for row in re.findall(r"<tr>(.*?)</tr>", body, re.S)]


def total_of(html: str) -> str:
    """The text of the table's footer: the run's total cost and duration."""
    return text_of(re.search(r"<tfoot>(.*?)</tfoot>", table_of(html), re.S).group(1))


def build(run: Path) -> str:
    return build_report(run).read_text(encoding="utf-8")


def three_games(run: Path) -> None:
    """Two played games (one with issues) and a crash, 10:20:03 to 10:31:13."""
    fps = {"average": 57.9, "low_1pct": 41.2, "stutters": 0}
    write_game(
        run,
        1,
        [
            meta("South of Midnight", "2026-11-26T10:20:03+08:00"),
            result(
                "played",
                0.122,
                reached_gameplay_after_s=69.4,
                played_s=182,
                fps=fps,
                end_time="2026-11-26T10:24:40+08:00",
            ),
        ],
    )
    write_game(
        run,
        2,
        [
            meta("Hi-Fi RUSH", "2026-11-26T10:24:55+08:00"),
            issue("stutter", 40.0),
            issue("frame_drop", 90.0),
            result(
                "played",
                0.148,
                reached_gameplay_after_s=100,
                played_s=181,
                fps={"average": 44.5, "low_1pct": 22, "stutters": 1},
                end_time="2026-11-26T10:29:50+08:00",
            ),
        ],
    )
    write_game(
        run,
        3,
        [
            meta("Crashy game", "2026-11-26T10:30:00+08:00"),
            issue("crash", 12.0),
            result("stopped: crash", 0.02, end_time="2026-11-26T10:31:13+08:00"),
        ],
    )


# --- S3.3.1 AC1: one row per game, plus the run's total cost and duration ---


def test_table_has_a_row_per_game_with_its_numbers(tmp_path):
    """S3.3.1 AC1"""
    three_games(tmp_path)

    rows = rows_of(build(tmp_path))

    assert rows == [
        "South of Midnight ✔ Pass 1:09 57.9 41.2 0 $0.122",
        "Hi-Fi RUSH ⚠ Warning 1:40 44.5 22 2 $0.148",
        "Crashy game ✖ Fail not reached not recorded not recorded 1 $0.020",
    ]


def test_table_has_column_headers_for_each_number(tmp_path):
    """S3.3.1 AC1 (the columns are named: name, verdict, time to gameplay, FPS, 1% low,
    issue count, cost)"""
    three_games(tmp_path)

    head = re.search(r"<thead>(.*?)</thead>", table_of(build(tmp_path)), re.S).group(1)

    assert text_of(head) == "Game Verdict Time to gameplay Average FPS 1% low Issues Cost"
    assert head.count('scope="col"') == 7


def test_each_row_links_to_its_games_section(tmp_path):
    """S3.3.1 AC1 (and F3.3 Done when: each row links to that game's section)"""
    three_games(tmp_path)

    html = build(tmp_path)
    links = re.findall(r'<a href="#(game-\d+)">', table_of(html))

    assert links == ["game-1", "game-2", "game-3"]
    for target in links:
        assert f'id="{target}"' in html


def test_table_shows_the_runs_total_cost_and_duration(tmp_path):
    """S3.3.1 AC1 (total cost is the sum of the games; duration is from the first game's
    start to the last game's end)"""
    three_games(tmp_path)

    total = total_of(build(tmp_path))

    assert "$0.290" in total
    assert "11:10" in total  # 10:20:03 to 10:31:13


def test_result_line_end_time_is_what_the_duration_uses_over_the_tester_log(tmp_path):
    """S3.3.1 AC1 (edge: with both an end_time and a tester.log, the end_time wins)"""
    three_games(tmp_path)
    (tmp_path / "tester.log").write_text(
        "10:00:00 INFO game_smoke_tester: Run folder: x\n10:59:00 INFO game_smoke_tester: y\n",
        encoding="utf-8",
    )

    assert "11:10" in total_of(build(tmp_path))


def test_duration_falls_back_to_the_tester_log_for_older_runs(tmp_path):
    """S3.3.1 AC1 (edge: run logs from before end_time; tracebacks have no time)"""
    write_game(tmp_path, 1, [meta("Old game", "2026-11-26T10:20:03+08:00"), result("played", 0)])
    (tmp_path / "tester.log").write_text(
        "10:20:03 INFO game_smoke_tester: Run folder: runs\\20261126-102003\n"
        "10:30:00 ERROR game_smoke_tester: Tester error\n"
        "Traceback (most recent call last):\n"
        '  File "x.py", line 1\n'
        "10:42:52 INFO game_smoke_tester.report: Report: runs\\20261126-102003\\report.html\n"
        "ValueError: 99:99:99 is not a time line\n",
        encoding="utf-8",
    )

    assert "22:49" in total_of(build(tmp_path))


def test_tester_log_duration_across_midnight(tmp_path):
    """S3.3.1 AC1 (edge: the tester.log's times have no date)"""
    write_game(tmp_path, 1, [meta("Late game", "2026-11-26T23:59:00+08:00"), result("played", 0)])
    (tmp_path / "tester.log").write_text(
        "23:59:00 INFO a: start\n00:01:30 INFO a: end\n", encoding="utf-8"
    )

    assert "2:30" in total_of(build(tmp_path))


def test_duration_without_end_times_or_tester_log_is_not_recorded(tmp_path):
    """S3.3.1 AC1 (edge: nothing to work the duration out from)"""
    write_game(tmp_path, 1, [meta("Old game", "2026-11-26T10:20:03+08:00"), result("played", 0)])

    assert "not recorded" in total_of(build(tmp_path))


def test_game_with_no_result_line_has_a_row_without_numbers_it_does_not_have(tmp_path):
    """S3.3.1 AC1 (edge: a run cut short)"""
    write_game(tmp_path, 1, [meta("Cut short", "2026-11-26T10:20:03+08:00")])

    rows = rows_of(build(tmp_path))

    assert rows == ["Cut short ? Inconclusive not reached not recorded not recorded 0 $0.000"]


def test_game_names_in_the_table_are_escaped(tmp_path):
    """S3.3.1 AC1 (edge: the name is run-log text)"""
    write_game(tmp_path, 1, [meta("<b>Bold</b>", "2026-11-26T10:20:03+08:00")])

    table = table_of(build(tmp_path))

    assert "<b>Bold</b>" not in table and "&lt;b&gt;Bold&lt;/b&gt;" in table


def test_an_empty_run_folder_has_no_table(tmp_path):
    """S3.3.1 AC1 (edge: no games)"""
    html = build(tmp_path)

    assert '<table class="results"' not in html and "No games in this run folder." in html


def test_fifty_games_build_fast_with_a_row_each(tmp_path):
    """S3.3.1 AC1 (largest realistic input: far more games than a run holds)"""
    for number in range(1, 51):
        write_game(
            tmp_path,
            number,
            [
                meta(f"Game {number}", "2026-11-26T10:00:00+08:00"),
                result(
                    "played", 0.1, reached_gameplay_after_s=30, end_time="2026-11-26T14:10:00+08:00"
                ),
            ],
        )

    started = time.perf_counter()
    html = build(tmp_path)
    elapsed_s = time.perf_counter() - started

    assert len(rows_of(html)) == 50
    assert "$5.000" in total_of(html) and "4:10:00" in total_of(html)
    assert elapsed_s < 1


def test_clock_time_shows_hours_past_an_hour():
    """S3.3.1 AC1 (a run's duration can pass an hour)"""
    assert clock_time(62) == "1:02"
    assert clock_time(3600 * 4 + 600) == "4:10:00"


# --- S3.3.1 AC2: a game that was skipped or didn't launch shows the reason, no numbers ---


def test_skipped_game_row_shows_the_reason_and_no_numbers(tmp_path):
    """S3.3.1 AC2 (skipped at the cost cap)"""
    three_games(tmp_path)
    write_game(
        tmp_path,
        4,
        [meta("Indiana Jones", "2026-11-26T10:31:20+08:00"), result("skipped: cost cap", 0.0)],
    )

    html = build(tmp_path)

    assert rows_of(html)[3] == "Indiana Jones ? Inconclusive skipped: cost cap"
    row = re.findall(
        r"<tr>(.*?)</tr>", re.search(r"<tbody>(.*?)</tbody>", html, re.S).group(1), re.S
    )[3]
    assert 'colspan="5"' in row


def test_game_that_did_not_launch_shows_the_reason_and_no_numbers(tmp_path):
    """S3.3.1 AC2 (didn't launch)"""
    write_game(
        tmp_path,
        1,
        [
            meta("Missing game", "2026-11-26T10:20:03+08:00"),
            result(
                "didn't launch: no window after 60 s", 0.0, end_time="2026-11-26T10:21:05+08:00"
            ),
        ],
    )

    rows = rows_of(build(tmp_path))

    assert rows == ["Missing game ? Inconclusive didn't launch: no window after 60 s"]


# --- B10: the run's spend is the sum of its games, not the largest ---


def test_summary_spend_is_the_sum_of_every_games_spend(tmp_path):
    """B10"""
    three_games(tmp_path)

    summary = re.search(r'<p class="summary">(.*?)</p>', build(tmp_path), re.S).group(1)

    assert "model spend $0.290" in summary
