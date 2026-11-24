# Manual tests

Checks only a person can judge: how something looks, feels or plays.
Write the steps once per feature, then record a result each run. Rules: the
standard's `testing.md` → Manual tests.

---

## F1.1 — Controller spike

**What to check:** a virtual Xbox controller plugged in by a script drives
an installed PC Game Pass game's menus, and is gone when the script ends.

**Steps:**
1. Install `vgamepad==0.2.0` in a venv with
   `VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true`. Activate it, or set `SPIKE_PYTHON`
   to its `python.exe` (`spikes/S1.1.1-controller/run.sh` uses that).
2. Run `bash spikes/S1.1.1-controller/run.sh check`: every line should say
   PASS.
3. Put the game at its title screen. Run
   `bash spikes/S1.1.1-controller/run.sh menu`, and within the 10 s
   countdown focus the game (or leave the terminal focused, to test
   without focus).
4. You should see: A leaves the title screen; the stick and D-pad move the
   highlight on the next screen; B goes back.
5. Run `menu` again and press Ctrl+C during the countdown, then open
   `joy.cpl`: "Controller (XBOX 360 For Windows)" should not be listed.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-24 | a96de44 + uncommitted spike fixes | Pass | `check`: pad visible to XInput (user index 0), A and left stick read back, all released, pad unplugged. The first plug-in on this PC failed with `VIGEM_ERROR_TARGET_NOT_PLUGGED_IN` while Windows set up its Xbox 360 driver (`xusb22`) for the first time; worked on retry. |
| 2026-11-24 | a96de44 + uncommitted spike fixes | Pass | S1.1.1 AC1, **South of Midnight**, game focused. A: title screen → difficulty screen. Stick left/right and D-pad left/right change the difficulty; up/down do nothing on that screen (it's a left/right selector). B: back to title. After the script unplugs the pad, the game shows "reconnect game controller". |
| 2026-11-24 | a96de44 + uncommitted spike fixes | Pass | S1.1.1 AC2, **South of Midnight**, terminal focused: the game reacted the same way, so it doesn't need focus. "Reconnect game controller" again on unplug. |
| 2026-11-24 | a96de44 + uncommitted spike fixes | Pass | S1.1.1 AC3, Ctrl+C during the countdown: no spike process left, no virtual Xbox 360 device present. `joy.cpl` first still listed "Controller (XBOX 360 For Windows)", gone when reopened. ("XBOX Synthetic Gamepad Bus" is the Xbox app's own device, present since boot.) |
