"""End-to-end logic harness for the Projectile Firing and Targeting Prototype (headless).

Builds the real ProjectileSandbox in an offscreen window with a fixed non-real-time clock and
exercises every rubric-critical behavior directly:

  * scene layout: tower at (0,0,0); exactly six targets uniform at radius 8.0, shared height
  * targets are white before impact; projectiles spawn at (0,0,2)
  * F spawns a distinct sphere each press
  * motion is frame-independent and exactly 6.0 units/second (60 fps vs 30 fps equal)
  * hit detection is manual proximity (no collision objects on the app)
  * a hit at <1.2 removes the projectile, increments the counter by exactly 1, shrinks the
    target to ~0 over 0.4 s, and turns it blue-dominant (B > R and B > G)
  * a miss past 15.0 removes the projectile and prints a miss message
  * after 20 consecutive F presses + simulation, no stale projectile nodes remain and the
    active list is empty (no removed-projectile updates)

Run:  python tests/test_logic.py
Exit code 0 = all passed.
"""

import io
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(HERE, "..", "project")
sys.path.insert(0, PROJECT)

from panda3d.core import loadPrcFileData
loadPrcFileData("", "window-type offscreen")
loadPrcFileData("", "audio-library-name null")
loadPrcFileData("", "clock-mode non-real-time")
loadPrcFileData("", "clock-frame-rate 60")

from panda3d.core import ClockObject
import main

RESULTS = []


def check(label, ok, detail=""):
    RESULTS.append(bool(ok))
    line = ("PASS" if ok else "FAIL") + "  " + label
    if detail:
        line += "   [" + detail + "]"
    print(line)


def count_render_spheres(app):
    """Count sphere projectile geometry still parented under render (stale-node probe)."""
    n = 0
    for child in app.render.getChildren():
        name = child.getName().lower()
        if "sphere" in name:
            n += 1
    return n


def step(app, frames):
    for _ in range(frames):
        app.taskMgr.step()


def run():
    app = main.ProjectileSandbox()
    clock = ClockObject.getGlobalClock()
    step(app, 2)

    # --------------------------------------------------------- A. scene layout
    check("App is a ShowBase", isinstance(app, main.ShowBase))

    tower_pos = app.tower.getPos()
    check("Tower node is at (0, 0, 0)",
          abs(tower_pos[0]) < 1e-6 and abs(tower_pos[1]) < 1e-6 and abs(tower_pos[2]) < 1e-6,
          "{}".format(tuple(round(v, 3) for v in tower_pos)))

    check("Exactly six targets", len(app.targets) == main.NUM_TARGETS,
          "{}".format(len(app.targets)))

    radii = [main.horizontal_radius(t["center"]) for t in app.targets]
    check("All targets at radius 8.0 on the horizontal plane",
          all(abs(r - main.TARGET_RING_RADIUS) < 1e-4 for r in radii),
          "radii={}".format([round(r, 3) for r in radii]))

    zs = [round(t["center"][2], 4) for t in app.targets]
    check("All targets share one height (uniform vertical placement)",
          len(set(zs)) == 1, "zs={}".format(zs))

    # uniform angular spacing
    angles = sorted(math.atan2(t["center"][1], t["center"][0]) for t in app.targets)
    gaps = [(angles[(i + 1) % len(angles)] - angles[i]) % (2 * math.pi)
            for i in range(len(angles))]
    expected = 2 * math.pi / main.NUM_TARGETS
    check("Targets are uniformly spaced by angle",
          all(abs(g - expected) < 1e-4 for g in gaps),
          "gaps(deg)={}".format([round(math.degrees(g), 1) for g in gaps]))

    # white before impact
    whites = [t["root"].getColor() for t in app.targets]
    check("Targets are white before impact",
          all(abs(c[0] - 1) < 1e-3 and abs(c[1] - 1) < 1e-3 and abs(c[2] - 1) < 1e-3
              for c in whites))

    # --------------------------------------------------- B. spawn at (0,0,2)
    app.fire()
    check("F press spawns one projectile", len(app.projectiles) == 1,
          "{}".format(len(app.projectiles)))
    spawn = app.projectiles[-1]["node"].getPos()
    check("Projectile spawns at (0, 0, 2)",
          abs(spawn[0]) < 1e-6 and abs(spawn[1]) < 1e-6 and abs(spawn[2] - 2.0) < 1e-6,
          "{}".format(tuple(round(v, 3) for v in spawn)))
    # distinct nodes per press
    app.fire()
    check("Each F press spawns a distinct projectile node",
          app.projectiles[-1]["node"] != app.projectiles[-2]["node"]
          and len(app.projectiles) == 2)
    # clear these two before motion tests
    for p in app.projectiles:
        p["node"].removeNode()
    app.projectiles = []

    # ---------------------------------------- C. frame-independent 6.0 u/s
    def travel_distance(frame_rate, frames):
        clock.setFrameRate(frame_rate)
        for p in app.projectiles:
            p["node"].removeNode()
        app.projectiles = []
        app.shots_fired = 0
        app.fire()
        node = app.projectiles[-1]["node"]
        p0 = node.getPos()
        step(app, frames)
        # the projectile may already be gone if it hit; for the short window it should not be
        if app.projectiles:
            p1 = app.projectiles[-1]["node"].getPos()
        else:
            p1 = node.getPos()
        return (p1 - p0).length()

    # 0.5 s of travel = 3.0 units (well short of the radius-8 target -> no hit during window)
    d60 = travel_distance(60, 30)
    d30 = travel_distance(30, 15)
    check("Speed is 6.0 u/s at 60 fps (3.0 units in 0.5 s)", abs(d60 - 3.0) < 0.05,
          "d60={:.4f}".format(d60))
    check("Speed is 6.0 u/s at 30 fps (3.0 units in 0.5 s)", abs(d30 - 3.0) < 0.05,
          "d30={:.4f}".format(d30))
    check("Movement is frame-independent (60 fps vs 30 fps equal)", abs(d60 - d30) < 0.02,
          "d60={:.4f} d30={:.4f}".format(d60, d30))
    # speed must stay exactly 6.0 even at a low simulated frame rate (no dt clamp distortion)
    d10 = travel_distance(10, 5)       # 0.5 s of sim time at 10 fps
    check("Speed is exactly 6.0 u/s at 10 fps (no dt-clamp distortion)", abs(d10 - 3.0) < 0.05,
          "d10={:.4f}".format(d10))
    # tidy up
    for p in app.projectiles:
        p["node"].removeNode()
    app.projectiles = []
    clock.setFrameRate(60)

    # ------------------------------------- C2. swept detection (no tunneling)
    # At a pathologically large dt the per-frame step (3.0 units) exceeds the 2.4-wide hit
    # window, so naive end-point-only detection would tunnel past the target. Swept (segment)
    # detection must still register the hit.
    for p in app.projectiles:
        p["node"].removeNode()
    app.projectiles = []
    app.shots_fired = 0
    app.destroyed = 0
    for t in app.targets:
        t["alive"] = True
        t["root"].setScale(1.0)
        t["root"].setColor(*main.COLOR_TARGET_WHITE)
    clock.setFrameRate(2)              # dt = 0.5 s -> step = 3.0 units (> 2.4 hit window)
    before_tunnel = app.destroyed
    app.fire()                         # aims at slot 0 (alive)
    tunnel_resolved = False
    for _ in range(60):
        step(app, 1)
        if not app.projectiles:
            tunnel_resolved = True
            break
    check("Large-dt shot still hits via swept detection (no tunneling)",
          tunnel_resolved and app.destroyed == before_tunnel + 1,
          "destroyed {} -> {}".format(before_tunnel, app.destroyed))
    clock.setFrameRate(60)

    # ------------------------------------------------- D. manual hit detection
    # ShowBase always defines a default `cTrav` slot (== 0 when no traverser is installed).
    # The real guarantee is that no traverser was installed and we added no custom collision
    # attributes; the static suite separately proves zero Collision* references in the source.
    check("No collision traverser is installed (default cTrav is falsy)",
          not getattr(app, "cTrav", None))
    check("App added no custom collision traverser / handler attributes",
          not any(hasattr(app, a) for a in ("ctrav", "pusher", "picker", "handler")))

    # --------------------------------------------------------- E. hit path
    app.projectiles = []
    app.shots_fired = 0
    app.destroyed = 0
    for t in app.targets:            # restore the ring (earlier sections destroyed some)
        t["alive"] = True
        t["root"].setScale(1.0)
        t["root"].setColor(*main.COLOR_TARGET_WHITE)
    before = app.destroyed
    target0 = app.targets[0]
    app.fire()                       # shot 0 aims at slot 0
    # simulate until the projectile resolves (hit) or a safety cap
    resolved = False
    for _ in range(2000):
        step(app, 1)
        if not app.projectiles:
            resolved = True
            break
    check("Projectile fired at a live target resolves (removed from list)", resolved)
    check("Destroyed counter incremented by exactly 1", app.destroyed == before + 1,
          "{} -> {}".format(before, app.destroyed))
    check("Hit target is marked not alive", target0["alive"] is False)
    hit_color = target0["root"].getColor()
    check("Hit target is blue-dominant (B > R and B > G)",
          hit_color[2] > hit_color[0] and hit_color[2] > hit_color[1],
          "rgba={}".format(tuple(round(c, 3) for c in hit_color)))

    # the shrink uses SHRINK_DURATION; after that much sim-time the scale is ~0
    check("SHRINK_DURATION is 0.4 s", abs(main.SHRINK_DURATION - 0.4) < 1e-9)
    step(app, int(0.45 * 60))        # advance ~0.45 s of sim time
    scale_after = target0["root"].getScale()[0]
    check("Hit target shrinks toward zero scale over 0.4 s", scale_after < 0.05,
          "scale={:.4f}".format(scale_after))

    # ------------------------------------------------------- F. miss path
    # fire again at slot 0 (now destroyed) -> the projectile should fly past and miss
    app.projectiles = []
    app.shots_fired = 0              # slot 0 again
    # capture stdout to confirm the miss message prints
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        app.fire()
        missed = False
        for _ in range(4000):
            step(app, 1)
            if not app.projectiles:
                missed = True
                break
    finally:
        sys.stdout = old
    out = buf.getvalue()
    check("Projectile aimed at a destroyed slot is removed (miss path)", missed)
    check("A missed-shot message was printed to the terminal",
          "miss" in out.lower(), repr(out.strip()[:80]))

    # ------------------------------------------------- G. cleanup after 20 F
    app.projectiles = []
    app.shots_fired = 0
    app.destroyed = 0
    # reset target liveness so hits and misses both occur across the 20 shots
    for t in app.targets:
        t["alive"] = True
        t["root"].setScale(1.0)
        t["root"].setColor(*main.COLOR_TARGET_WHITE)
    spheres_before = count_render_spheres(app)
    for _ in range(20):
        app.fire()
    # run long enough for every projectile to hit or exceed the max radius
    for _ in range(6000):
        step(app, 1)
        if not app.projectiles:
            break
    check("No active projectiles remain after 20 F presses", len(app.projectiles) == 0,
          "{} active".format(len(app.projectiles)))
    spheres_after = count_render_spheres(app)
    check("No stale projectile sphere nodes remain under render",
          spheres_after == spheres_before,
          "{} -> {}".format(spheres_before, spheres_after))

    # ----------------------------------------------------------- summary
    passed = sum(1 for r in RESULTS if r)
    total = len(RESULTS)
    print("\n{} / {} logic checks passed".format(passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(run())
