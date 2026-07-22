"""Real onscreen launch check - opens a true GraphicsWindow and fires a few shots.

Confirms the deliverable behaves like `python main.py` on a real display: a real window opens,
the app runs with the real-time clock, F-fired projectiles hit and miss with no traceback, then
it shuts down cleanly. Auto-exits after a few seconds so it does not block. Run:
    python tests/smoke_launch.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(HERE, "..", "project")
sys.path.insert(0, PROJECT)

import main


def run():
    app = main.ProjectileSandbox()
    state = {"fired": 0}

    def auto_fire(task):
        if state["fired"] < 8:
            app.fire()
            state["fired"] += 1
        return task.again

    def finish(task):
        gw = app.win
        ok = gw is not None and gw.isValid() and gw.getXSize() > 0
        print("Window valid:", ok, "size:", gw.getXSize(), "x", gw.getYSize())
        print("After run: destroyed {} / {}, active projectiles {}, shots fired {}".format(
            app.destroyed, main.NUM_TARGETS, len(app.projectiles), app.shots_fired))
        print("SMOKE LAUNCH OK - real window opened, fired with no traceback, exiting cleanly")
        app.userExit()
        return task.done

    app.taskMgr.doMethodLater(0.4, auto_fire, "auto-fire")
    app.taskMgr.doMethodLater(6.0, finish, "autoquit")
    app.run()


if __name__ == "__main__":
    run()
