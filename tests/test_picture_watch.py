"""Unit tests for game_smoke_tester.picture_watch: freezes (S2.3.1) and black screens (S2.3.2).

PictureChecker is fed pictures twice a second with made-up session times
and what the agent is doing, as the watch's thread would feed it; no
threads, no real time.
"""

from PIL import Image, ImageDraw

from game_smoke_tester.agent import PlaySnapshot
from game_smoke_tester.picture_watch import SAMPLE_S, PictureChecker

SIZE = (256, 160)
BLUE = (30, 60, 90)
PLAYING = PlaySnapshot(playing=True, screen_type="gameplay", last_input_s=None)


def picture(bar_x: int, size: int = 40, colour=BLUE) -> Image.Image:
    """A blue picture with a white bar at bar_x; a different bar_x is a different picture."""
    image = Image.new("RGB", SIZE, colour)
    ImageDraw.Draw(image).rectangle((bar_x, 0, bar_x + size, SIZE[1]), fill=(255, 255, 255))
    return image


def feed(checker, frames, state=None, start_s=0.0, inputs=True) -> list[tuple]:
    """Sample each frame SAMPLE_S apart from start_s; with inputs, the agent pressed
    something at every sample. Returns the issues the checker gave back."""
    issues = []
    for n, frame in enumerate(frames):
        now_s = start_s + n * SAMPLE_S
        snapshot = state or PLAYING
        if inputs:
            snapshot = PlaySnapshot(snapshot.playing, snapshot.screen_type, now_s)
        issues += checker.sample(now_s, frame, snapshot)
    return issues


def moving(count: int) -> list[Image.Image]:
    return [picture((n * 30) % 200) for n in range(count)]


def still(count: int) -> list[Image.Image]:
    return [picture(100)] * count


# --- S2.3.1 AC1: a picture still for 10 s while the agent sends input is a freeze ---


def test_a_picture_still_for_12_s_while_pressing_is_one_freeze_with_its_start_and_duration():
    """S2.3.1 AC1"""
    checker = PictureChecker()

    issues = feed(checker, moving(10) + still(25) + moving(10))  # still from 5 s to 17.5 s

    assert issues == [(5.0, "freeze", {"duration_s": 12.5})]
    assert checker.finish(22.5) == []


def test_a_freeze_still_going_when_the_session_ends_is_recorded_so_far():
    """S2.3.1 AC1 (edge: the session ends mid-freeze)"""
    checker = PictureChecker()

    assert feed(checker, moving(4) + still(30)) == []
    assert checker.finish(18.0) == [(2.0, "freeze", {"duration_s": 16.0})]


def test_a_change_under_0_1_percent_of_the_picture_is_still_a_freeze():
    """S2.3.1 AC1 (a blinking cursor or a clock doesn't hide a freeze; under 0.1% since B13)"""
    tiny = [picture(100)] * 12 + [_with_spot(picture(100))] * 13 + [picture(100)] * 5

    issues = feed(PictureChecker(), moving(2) + tiny + moving(2))

    assert [issue[1] for issue in issues] == ["freeze"]


def test_a_picture_still_for_under_10_s_is_not_a_freeze():
    """S2.3.1 AC1 (edge: 9.5 s still)"""
    checker = PictureChecker()

    assert feed(checker, moving(4) + still(20) + moving(4)) == []
    assert checker.finish(14.0) == []


def test_two_freezes_are_two_issues():
    """S2.3.1 AC1 (edge: each freeze once)"""
    frames = moving(2) + still(22) + moving(3) + [picture(10)] * 22 + moving(2)

    issues = feed(PictureChecker(), frames)

    assert [issue[1] for issue in issues] == ["freeze", "freeze"]


def test_a_full_play_session_of_moving_pictures_has_no_freeze():
    """S2.3.1 AC1 (largest realistic input: 3 minutes of play, 360 samples)"""
    checker = PictureChecker()

    assert feed(checker, moving(360)) == []
    assert checker.finish(180.0) == []


# --- S2.3.1 AC2: no input, a menu or loading screen, or not playing: nothing ---


def test_a_still_picture_without_input_is_not_a_freeze():
    """S2.3.1 AC2 (the agent isn't sending input: it's waiting)"""
    checker = PictureChecker()

    assert feed(checker, moving(4) + still(30) + moving(2), inputs=False) == []
    assert checker.finish(18.0) == []


def test_input_only_before_the_picture_went_still_is_not_input_during_it():
    """S2.3.1 AC2 (edge: the last press came before the picture stopped changing)"""
    checker = PictureChecker()
    feed(checker, moving(4))  # pressing up to 1.5 s
    waited = PlaySnapshot(True, "gameplay", last_input_s=1.5)

    issues = [checker.sample(2.0 + n * SAMPLE_S, picture(100), waited) for n in range(30)]

    assert [issue for found in issues for issue in found] == []
    assert checker.finish(17.0) == []


def test_a_still_menu_or_loading_screen_is_not_a_freeze():
    """S2.3.1 AC2 (the screen type is menu or loading)"""
    for screen_type in ("menu", "loading"):
        checker = PictureChecker()
        state = PlaySnapshot(True, screen_type, None)

        assert feed(checker, moving(4) + still(30) + moving(2), state=state) == []
        assert checker.finish(18.0) == []


def test_a_still_picture_before_play_starts_is_not_a_freeze():
    """S2.3.1 AC2 (edge: only during play)"""
    checker = PictureChecker()
    state = PlaySnapshot(False, "gameplay", None)

    assert feed(checker, still(30), state=state) == []
    assert checker.finish(15.0) == []


def test_no_picture_ends_a_still_stretch():
    """S2.3.1 AC2 (edge: a missing frame, such as a minimised window, starts the count over)"""
    frames = still(15) + [None] + still(15)

    assert feed(PictureChecker(), frames) == []


def _with_spot(image: Image.Image) -> Image.Image:
    """image with a small white spot: well under 1% of the picture."""
    spotted = image.copy()
    ImageDraw.Draw(spotted).rectangle((5, 5, 7, 7), fill=(255, 255, 255))
    return spotted


# --- S2.3.2 AC1: 98% or more near-black for 10 s or more during play is a black screen ---


def black(count: int, lit_share: float = 0.0) -> list[Image.Image]:
    """count black pictures, with a lit block covering lit_share of the picture."""
    image = Image.new("RGB", SIZE, (0, 0, 0))
    if lit_share:
        width = round(SIZE[0] * lit_share)
        ImageDraw.Draw(image).rectangle((0, 0, width - 1, SIZE[1]), fill=(200, 200, 200))
    return [image] * count


def test_a_black_screen_for_12_s_is_one_issue_with_its_start_and_duration():
    """S2.3.2 AC1"""
    checker = PictureChecker()

    issues = feed(checker, moving(4) + black(24) + moving(4))  # black from 2 s to 14 s

    assert issues == [(2.0, "black_screen", {"duration_s": 12.0})]
    assert checker.finish(16.0) == []


def test_a_nearly_black_screen_with_a_little_light_is_still_black():
    """S2.3.2 AC1 (98% or more near-black: 1% lit still counts)"""
    issues = feed(PictureChecker(), moving(2) + black(24, lit_share=0.01) + moving(2))

    assert [issue[1] for issue in issues] == ["black_screen"]


def test_a_black_screen_still_going_when_the_session_ends_is_recorded_so_far():
    """S2.3.2 AC1 (edge: the session ends on black)"""
    checker = PictureChecker()

    assert feed(checker, moving(2) + black(30)) == []
    assert checker.finish(16.0) == [(1.0, "black_screen", {"duration_s": 15.0})]


def test_a_black_screen_is_not_also_a_freeze():
    """S2.3.2 AC1 (edge: black and unchanging while pressing is one black screen, no freeze)"""
    checker = PictureChecker()

    issues = feed(checker, moving(2) + black(30) + moving(2)) + checker.finish(17.0)

    assert [issue[1] for issue in issues] == ["black_screen"]


# --- S2.3.2 AC2: a dark scene with some light, or black under 10 s, is nothing ---


def test_a_dark_scene_with_some_lit_pixels_is_not_a_black_screen():
    """S2.3.2 AC2 (5% lit: a dark scene, not a black screen)"""
    checker = PictureChecker()

    issues = feed(checker, moving(2) + black(30, lit_share=0.05) + moving(2), inputs=False)

    assert issues == [] and checker.finish(17.0) == []


def test_a_fade_through_black_under_10_s_is_not_a_black_screen():
    """S2.3.2 AC2 (a 6 s fade)"""
    checker = PictureChecker()

    assert feed(checker, moving(2) + black(12) + moving(2)) == []
    assert checker.finish(8.0) == []


def test_a_black_screen_before_play_starts_is_not_recorded():
    """S2.3.2 AC2 (edge: only during play, not a loading screen before it)"""
    checker = PictureChecker()

    assert feed(checker, black(30), state=PlaySnapshot(False, "loading", None)) == []
    assert checker.finish(15.0) == []


# --- B13: a small character changing pose in a still 2D scene is not a freeze ---


def small_character(x: int) -> Image.Image:
    """A still scene with a small character (14 px of 256) at x: Hornet in Silksong."""
    image = Image.new("RGB", SIZE, (40, 90, 50))
    ImageDraw.Draw(image).rectangle((x, 100, x + 13, 113), fill=(220, 220, 220))
    return image


def test_a_small_character_attacking_in_place_is_not_a_freeze():
    """B13 (Silksong's exit run: Hornet slashing in one spot changed 0.1-0.8% of the picture
    and was called a freeze 3 times)"""
    checker = PictureChecker()
    poses = [small_character(100 + (n % 3) * 3) for n in range(40)]  # 0.4-0.6% between poses

    issues = feed(checker, moving(2) + poses + moving(2)) + checker.finish(23.0)

    assert issues == []
