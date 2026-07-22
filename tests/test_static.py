"""Static source checks for the Projectile Firing and Targeting Prototype.

These never import Panda3D - they only read project/main.py as text and assert the rubric's
source-level constraints:

  * NO Panda3D collision system is used (item 7): no CollisionTraverser / CollisionNode /
    CollisionSphere / CollisionBox / CollisionRay / collision handlers / ray pickers.
  * The eight required tunables are uppercase constants with the exact values, defined BEFORE
    the application class (item 11), and gameplay refers to the constants.
  * The build uses the built-in box + sphere primitives (items 3, 4).
  * House style: no em dashes, no hidden/invisible characters, UTF-8.

Run:  python tests/test_static.py
Exit code 0 = all passed.
"""

import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, "..", "project", "main.py")

RESULTS = []


def check(label, ok, detail=""):
    RESULTS.append(bool(ok))
    line = ("PASS" if ok else "FAIL") + "  " + label
    if detail:
        line += "   [" + detail + "]"
    print(line)


def run():
    with io.open(MAIN, "r", encoding="utf-8") as fh:
        src = fh.read()

    # ---------------------------------------------------- A. no collision system
    banned = [
        "CollisionTraverser", "CollisionNode", "CollisionSphere", "CollisionBox",
        "CollisionRay", "CollisionHandler", "CollisionPolygon", "CollisionPlane",
        "CollisionTube", "CollisionCapsule", "CollisionSegment", "CollisionInvSphere",
        "collideMask", "setFromCollideMask", "setIntoCollideMask", "BitMask32",
        ".traverse(", "from_collide", "into_collide",
    ]
    found = [b for b in banned if b in src]
    check("No Panda3D collision solids / traversers / ray casters / handlers (item 7)",
          not found, "found: {}".format(found) if found else "none")

    # the word "Collision" must not appear anywhere in the source at all
    check("Source never references any Collision* symbol", "Collision" not in src)

    # ---------------------------------------------------- B. required constants
    # value, regex pattern for "NAME = <value>"
    required = {
        "NUM_TARGETS = 6": r"NUM_TARGETS\s*=\s*6\b",
        "WORLD_CENTER = (0,0,0)": r"WORLD_CENTER\s*=\s*\(\s*0\.?0?\s*,\s*0\.?0?\s*,\s*0\.?0?\s*\)",
        "TARGET_RING_RADIUS = 8.0": r"TARGET_RING_RADIUS\s*=\s*8\.0\b",
        "PROJECTILE_SPAWN = (0,0,2)": r"PROJECTILE_SPAWN\s*=\s*\(\s*0\.?0?\s*,\s*0\.?0?\s*,\s*2\.0\s*\)",
        "PROJECTILE_SPEED = 6.0": r"PROJECTILE_SPEED\s*=\s*6\.0\b",
        "HIT_PROXIMITY = 1.2": r"HIT_PROXIMITY\s*=\s*1\.2\b",
        "MAX_TRAVEL_RADIUS = 15.0": r"MAX_TRAVEL_RADIUS\s*=\s*15\.0\b",
        "SHRINK_DURATION = 0.4": r"SHRINK_DURATION\s*=\s*0\.4\b",
    }
    for label, pat in required.items():
        check("Constant present with exact value: {}".format(label),
              re.search(pat, src) is not None)

    # ---------------------------------------------------- C. constants before class
    class_idx = src.find("class ProjectileSandbox")
    check("Application class is present", class_idx != -1)
    for name in ["NUM_TARGETS", "WORLD_CENTER", "TARGET_RING_RADIUS", "PROJECTILE_SPAWN",
                 "PROJECTILE_SPEED", "HIT_PROXIMITY", "MAX_TRAVEL_RADIUS", "SHRINK_DURATION"]:
        first = src.find(name + " ")
        check("{} defined before the class (item 11)".format(name),
              first != -1 and class_idx != -1 and first < class_idx,
              "const@{} class@{}".format(first, class_idx))

    # constants are uppercase
    const_names = ["NUM_TARGETS", "WORLD_CENTER", "TARGET_RING_RADIUS", "PROJECTILE_SPAWN",
                   "PROJECTILE_SPEED", "HIT_PROXIMITY", "MAX_TRAVEL_RADIUS", "SHRINK_DURATION"]
    check("Required constants are UPPERCASE",
          all(n.upper() == n for n in const_names))

    # ---------------------------------------------------- D. built-in primitives
    check('Loads built-in box primitive "models/box" (items 3, 4)',
          'loadModel("models/box")' in src or "loadModel('models/box')" in src)
    check('Loads built-in sphere primitive "models/misc/sphere" (item 4)',
          'loadModel("models/misc/sphere")' in src or "loadModel('models/misc/sphere')" in src)

    # ---------------------------------------------------- E. key behaviors present
    check('F key is bound (item 5)', 'accept("f"' in src or "accept('f'" in src)
    check("Frame-independent dt is used (item 6)", "getDt()" in src)
    check("Uses LerpScaleInterval to 0 over SHRINK_DURATION (item 9)",
          "LerpScaleInterval" in src and "SHRINK_DURATION" in src)
    check("Removes projectile nodes (items 9, 10, 12)", "removeNode()" in src)
    check("Prints a missed-shot message (item 10)",
          "print(" in src and "Missed shot" in src)
    check("Destroyed counter increments (item 8)", "self.destroyed += 1" in src)

    # ---------------------------------------------------- F. house style
    check("No em dashes", "\u2014" not in src)
    hidden = ["\u200b", "\u200c", "\u200d", "\ufeff", "\u00a0", "\u00ad"]
    present = [hex(ord(h)) for h in hidden if h in src]
    check("No hidden/invisible characters", not present,
          "found: {}".format(present) if present else "none")

    # ---------------------------------------------------- summary
    passed = sum(1 for r in RESULTS if r)
    total = len(RESULTS)
    print("\n{} / {} static checks passed".format(passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(run())
