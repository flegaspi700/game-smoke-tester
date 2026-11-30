"""End-to-end tests for the run command, game_smoke_tester.run.main() (S1.5.1, S1.5.2).

main() is called in-process with a fake model (decisions 2026-11-24, run
command); the stand-in game, window capture, virtual pad and run folder are
real. Keep games closed while these run: the virtual pad plugs in. Built
for S1.5.1 and S1.5.2; S3.1.1 AC4 (the video); S2.2.1 and S2.2.2 (frame
times, with the real PresentMon).
"""

import time
import uuid

import pytest

from game_smoke_tester import frame_rate
from game_smoke_tester.run import EXIT_FAILED, EXIT_OK, EXIT_STOPPED, main
from tests.run_helpers import (
    FakeDecider,
    game_log,
    run_folders,
    show_frame_log,
    tagged_still_running,
    write_config,
)
from tests.tagged import end_tagged
from tests.video_helpers import read_video
from tests.xinput import connected_slots

KEY = "AIza-test-key-not-real-456"


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)


# --- S1.5.1 AC1: a run folder with the run log and screenshots; exit code 0 ---


def test_run_leaves_a_run_folder_with_the_run_log_and_screenshots(tmp_path, tag, key):
    """S1.5.1 AC1; S3.2.2 AC4 (the report, after a finished run)"""
    runs = tmp_path / "runs"
    config = write_config(tmp_path, tag)

    code = main([str(config)], make_decider=FakeDecider, runs_dir=runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    assert (run_folder / "tester.log").exists()
    lines = game_log(run_folder)
    assert lines[0]["type"] == "meta" and lines[0]["game"] == "Stand-in game"
    steps = [line for line in lines if line["type"] == "step"]
    assert steps and all(
        (run_folder / "1-stand-in-game" / s["screenshot_file"]).exists() for s in steps
    )
    assert lines[-1]["type"] == "result" and lines[-1]["outcome"] == "played"
    assert tagged_still_running(tag) == []
    report = (run_folder / "report.html").read_text(encoding="utf-8")  # S3.2.2 AC4
    assert "Stand-in game" in report and "played" in report


def test_a_game_that_does_not_launch_is_recorded_and_the_run_still_finishes(tmp_path, key):
    """S1.5.1 AC1 (edge: the launch target doesn't exist)"""
    runs = tmp_path / "runs"
    config = tmp_path / "games.toml"
    config.write_text(
        '[[games]]\nname = "Stand-in game"\ncommand = ["no_such_game.exe"]\n', encoding="utf-8"
    )

    code = main([str(config)], make_decider=FakeDecider, runs_dir=runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    result = game_log(run_folder)[-1]
    assert result["outcome"].startswith("didn't launch:") and "not found" in result["outcome"]


# --- S1.5.1 AC2: a bad config exits non-zero with the error and makes no run folder ---


@pytest.mark.parametrize(
    "config_text",
    [
        None,
        "",
        '[[games]]\nname = "No target"\n',
        '[[games]]\nname = "G"\ncommand = ["g.exe"]\nplay_time_min = -1\n',
    ],
)
def test_bad_config_exits_non_zero_with_the_error_and_no_run_folder(
    tmp_path, key, capsys, config_text
):
    """S1.5.1 AC2 (missing file, no games, no launch target, bad number)"""
    runs = tmp_path / "runs"
    config = tmp_path / "games.toml"
    if config_text is not None:
        config.write_text(config_text, encoding="utf-8")

    code = main([str(config)], make_decider=FakeDecider, runs_dir=runs)

    assert code == EXIT_FAILED
    assert "games.toml" in capsys.readouterr().err
    assert run_folders(runs) == []


def test_no_config_argument_shows_the_usage(tmp_path, capsys):
    """S1.5.1 AC2 (edge: no config given)"""
    with pytest.raises(SystemExit) as stopped:
        main([], runs_dir=tmp_path / "runs")

    assert stopped.value.code == 2
    assert "usage" in capsys.readouterr().err.lower()


# --- S1.5.1 AC3: no API key stops before launching anything, naming the variable ---


def test_missing_api_key_stops_before_launching_and_names_the_variable(
    tmp_path, tag, monkeypatch, capsys
):
    """S1.5.1 AC3"""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    runs = tmp_path / "runs"

    code = main([str(write_config(tmp_path, tag))], make_decider=FakeDecider, runs_dir=runs)

    assert code == EXIT_FAILED
    assert "GEMINI_API_KEY" in capsys.readouterr().err
    assert run_folders(runs) == []
    assert tagged_still_running(tag, wait_s=0) == []


# --- S1.5.2: a stopped or broken run cleans up and still records what happened ---


def pads_back_to(before: set[int], timeout_s: float = 2) -> bool:
    """True once no XInput slot is in use beyond those in before (the run's pad is gone)."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if connected_slots() <= before:
            return True
        time.sleep(0.05)
    return False


def test_ctrl_c_mid_run_cleans_up_and_marks_the_game_stopped_by_user(tmp_path, tag, key):
    """S1.5.2 AC1 (Ctrl+C raised at step 3, as the console would); S3.2.2 AC4 (report)"""
    runs, before = tmp_path / "runs", connected_slots()
    stop_at_3 = lambda: FakeDecider(raise_at_step=(3, KeyboardInterrupt()))  # noqa: E731

    code = main([str(write_config(tmp_path, tag))], make_decider=stop_at_3, runs_dir=runs)

    assert code == EXIT_STOPPED
    [run_folder] = run_folders(runs)
    result = game_log(run_folder)[-1]
    assert result["type"] == "result" and result["outcome"] == "stopped by user"
    assert "stopped by user" in (run_folder / "report.html").read_text(encoding="utf-8")
    assert tagged_still_running(tag) == []
    assert pads_back_to(before)


def test_unexpected_error_mid_run_cleans_up_and_records_the_error(tmp_path, tag, key):
    """S1.5.2 AC2 (the error's message even contains the key: it must be redacted);
    S3.2.2 AC4 (the report shows the outcome and the error)"""
    runs, before = tmp_path / "runs", connected_slots()
    boom = RuntimeError(f"capture exploded near {KEY}")
    explode_at_3 = lambda: FakeDecider(raise_at_step=(3, boom))  # noqa: E731

    code = main([str(write_config(tmp_path, tag))], make_decider=explode_at_3, runs_dir=runs)

    assert code == EXIT_FAILED
    [run_folder] = run_folders(runs)
    result = game_log(run_folder)[-1]
    assert result["outcome"] == "tester error" and "capture exploded" in result["error"]
    tester_log = (run_folder / "tester.log").read_text(encoding="utf-8")
    assert "capture exploded" in tester_log and "Traceback" in tester_log
    report = (run_folder / "report.html").read_text(encoding="utf-8")
    assert "tester error" in report and "capture exploded" in report and KEY not in report
    assert KEY not in tester_log and KEY not in (
        run_folder / "1-stand-in-game" / "run_log.jsonl"
    ).read_text(encoding="utf-8")
    assert tagged_still_running(tag) == []
    assert pads_back_to(before)


# --- S3.1.1 AC4: the run command leaves the game's video ---


def test_run_leaves_a_video_covering_the_session(tmp_path, tag, key):
    """S3.1.1 AC4"""
    runs = tmp_path / "runs"

    code = main([str(write_config(tmp_path, tag))], make_decider=FakeDecider, runs_dir=runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    result = game_log(run_folder)[-1]
    assert result["video"] == "video.mp4"
    session_s = result["reached_gameplay_after_s"] + result["played_s"]
    video = read_video(run_folder / "1-stand-in-game" / "video.mp4")
    assert abs(video.duration_s - session_s) <= 1, (video.duration_s, session_s)


# --- S2.2.1 AC2: no frame-time tool: the run carries on, and the report says why ---


def test_run_without_presentmon_carries_on_and_the_report_says_fps_not_recorded(
    tmp_path, tag, key, monkeypatch
):
    """S2.2.1 AC2 (the run and its report)"""
    monkeypatch.setattr(frame_rate, "PRESENTMON", str(tmp_path / "no_such_presentmon.exe"))
    runs = tmp_path / "runs"

    code = main([str(write_config(tmp_path, tag))], make_decider=FakeDecider, runs_dir=runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    result = game_log(run_folder)[-1]
    assert result["outcome"] == "played"
    assert result["fps_not_recorded"].startswith("PresentMon not found")
    report = (run_folder / "report.html").read_text(encoding="utf-8")
    assert "FPS not recorded: PresentMon not found" in report


# --- S2.2.1 AC1 and S2.2.2 AC1 through the run: fps lines, summary, report ---


def test_run_on_a_direct3d_game_records_fps_lines_and_the_play_period_summary(
    tmp_path, tag, key, request
):
    """S2.2.1 AC1, S2.2.2 AC1 (the components together: PresentMon, summary, run log, report)"""
    runs = tmp_path / "runs"
    frame_log = tmp_path / "frames.log"  # B12's diagnostic, shown only if the test fails
    request.addfinalizer(lambda: show_frame_log(frame_log))
    config = write_config(tmp_path, tag, game_args=("--direct3d", "--frame-log", str(frame_log)))

    code = main([str(config)], make_decider=FakeDecider, runs_dir=runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    lines = game_log(run_folder)
    result = lines[-1]
    assert result["outcome"] == "played" and "fps_not_recorded" not in result, result
    assert abs(result["fps"]["average"] - 60) <= 6, result["fps"]  # 10%: video and pad running
    fps_lines = [line for line in lines if line["type"] == "fps"]
    assert len(fps_lines) >= 5 and all(line["fps"] > 0 for line in fps_lines)
    assert (run_folder / "1-stand-in-game" / "frame_times.csv").exists()
    report = (run_folder / "report.html").read_text(encoding="utf-8")
    assert "Average FPS" in report and "FPS not recorded" not in report


# --- B5: video lag goes into the run log as an issue, so the report shows it ---


def test_video_lag_is_written_to_the_run_log_as_an_issue(tmp_path, tag, key, monkeypatch):
    """B5 (the run's encoder takes 10 frames a second)"""
    import sys
    from pathlib import Path

    from game_smoke_tester.recorder import Recorder

    slow = Path(__file__).parent / "slow_encoder.py"

    def command(self, ffmpeg, encoder):
        width, height = self.size
        return [sys.executable, str(slow), str(width * height * 3 // 2), "10"]

    monkeypatch.setattr(Recorder, "_command", command)
    runs = tmp_path / "runs"

    code = main([str(write_config(tmp_path, tag))], make_decider=FakeDecider, runs_dir=runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    lines = game_log(run_folder)
    lags = [line for line in lines if line["type"] == "issue" and line["kind"] == "video_lag"]
    assert lags and lags[0]["detail"]["max_behind_s"] >= 1
    assert lines[-1]["type"] == "result"  # the lag lines come before the result line
    assert "video lag at" in (run_folder / "report.html").read_text(encoding="utf-8")
