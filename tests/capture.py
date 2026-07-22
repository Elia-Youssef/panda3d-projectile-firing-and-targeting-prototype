"""Render still frames of the prototype to PNGs for visual review (offscreen).

Captures: the idle start scene, a frame with projectiles in flight, a frame just after some
hits (blue shrinking targets + counter), and a frame after the whole ring is cleared. Run:
    python tests/capture.py [out_dir]
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(HERE, "..", "project")
sys.path.insert(0, PROJECT)

OUT = sys.argv[1] if len(sys.argv) > 1 else HERE

from panda3d.core import loadPrcFileData
loadPrcFileData("", "window-type offscreen")
loadPrcFileData("", "audio-library-name null")
loadPrcFileData("", "win-size 1280 720")
loadPrcFileData("", "clock-mode non-real-time")
loadPrcFileData("", "clock-frame-rate 60")

from panda3d.core import Filename, ClockObject
import main

_GC = ClockObject.getGlobalClock()
_GC.setMode(ClockObject.MNonRealTime)
_GC.setDt(1.0 / 60.0)


def save(app, name):
    for _ in range(2):
        app.taskMgr.step()
    path = os.path.join(OUT, name)
    app.win.saveScreenshot(Filename.fromOsSpecific(path))
    print("saved", path, " destroyed:", app.destroyed, " active:", len(app.projectiles))


def run():
    app = main.ProjectileSandbox()
    for _ in range(10):
        app.taskMgr.step()
    save(app, "shot_start.png")

    # fire two shots, capture them in flight a short time later
    app.fire()
    app.fire()
    for _ in range(45):
        app.taskMgr.step()
    save(app, "shot_inflight.png")

    # let those resolve into hits, then capture the blue shrinking targets
    for _ in range(90):
        app.taskMgr.step()
    save(app, "shot_hits.png")

    # clear the rest of the ring
    for _ in range(4):
        app.fire()
        for _ in range(120):
            app.taskMgr.step()
    save(app, "shot_cleared.png")

    # top-down overview to verify the six-target ring at radius 8 around the tower
    app.camera.setPos(0, 0, 34)
    app.camera.setHpr(0, -90, 0)
    app.graphicsEngine.renderFrame()
    app.graphicsEngine.renderFrame()
    app.win.saveScreenshot(Filename.fromOsSpecific(os.path.join(OUT, "shot_topdown.png")))
    print("saved", os.path.join(OUT, "shot_topdown.png"))
    return 0


if __name__ == "__main__":
    sys.exit(run())
