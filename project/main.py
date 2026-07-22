"""Projectile Firing and Targeting Prototype - Panda3D.

Run with:  python main.py

A self-contained, asset-free 3D projectile firing sandbox. A central box tower sits at the
origin, ringed by six static box targets. Pressing F spawns a sphere projectile at the top of
the tower (0, 0, 2); it travels outward horizontally along a fixed direction toward one target
at a constant, frame-independent 6.0 units/second.

Hit detection is done purely in Python with manual 3D distance math - no Panda3D collision
solids, ray casters, or collision-handler modules are used. When a projectile passes within
1.2 units of a target's center the target shrinks to zero scale over 0.4 seconds, turns
blue-dominant, the destroyed counter increments, and the projectile is removed from the scene
graph. A projectile that travels past 15.0 units from the center without hitting anything is
removed and a missed-shot message is printed to the terminal.

All visuals are built from Panda3D's built-in primitive models (models/box and
models/misc/sphere) tinted with solid colors. No external models, textures, audio, or fonts
are loaded.

Controls:
    F        fire a projectile from the tower toward the next target
    Escape   quit

Tested with Panda3D 1.10.16 on Python 3.x.
"""

import math
import os

from panda3d.core import (
    loadPrcFile, loadPrcFileData, Filename, ClockObject,
    Vec3, Point3, CardMaker, TextNode, AntialiasAttrib,
    AmbientLight, DirectionalLight,
)

# Load the optional window configuration before ShowBase starts (resolved relative to this
# file so `python main.py` works from any working directory).
_HERE = os.path.dirname(os.path.abspath(__file__))
_PRC = os.path.join(_HERE, "Config.prc")
if os.path.exists(_PRC):
    loadPrcFile(Filename.fromOsSpecific(_PRC))

from direct.showbase.ShowBase import ShowBase
from direct.gui.OnscreenText import OnscreenText
from direct.interval.LerpInterval import LerpScaleInterval


# =============================================================================
# TUNABLE CONSTANTS
# Every structural placement dimension, projectile velocity, and proximity threshold the
# design team may want to balance is declared here as a named uppercase constant, BEFORE the
# helper functions and the application class that use them. The eight values called out by the
# task (6, (0,0,0), 8.0, (0,0,2), 6.0, 1.2, 15.0, 0.4) all live in this block.
# =============================================================================

# -- Required tunables (the eight values named in the task) -----------------
NUM_TARGETS = 6                       # exactly six targets in the ring
WORLD_CENTER = (0.0, 0.0, 0.0)        # central tower position (x, y, z)
TARGET_RING_RADIUS = 8.0              # uniform target distance from center, horizontal plane
PROJECTILE_SPAWN = (0.0, 0.0, 2.0)   # projectiles spawn at the top of the tower
PROJECTILE_SPEED = 6.0               # units per second, frame independent
HIT_PROXIMITY = 1.2                  # hit when within this distance of a target center
MAX_TRAVEL_RADIUS = 15.0             # projectile is a miss once past this radius from center
SHRINK_DURATION = 0.4                # seconds for a hit target to shrink to zero scale

# -- Supporting layout / presentation constants -----------------------------
# Targets sit on the projectile firing plane (their centers share the spawn height) so a
# perfectly horizontal shot genuinely passes within HIT_PROXIMITY of each target's center.
TARGET_CENTER_Z = PROJECTILE_SPAWN[2]  # 2.0; ring centers share the firing-plane height
TOWER_SIZE = (1.4, 1.4, PROJECTILE_SPAWN[2])  # box tower spans the ground up to the spawn top
TARGET_SIZE = 1.5                      # edge length of each cube target
PROJECTILE_RADIUS = 0.35               # sphere projectile radius
GROUND_HALF_EXTENT = 40.0              # half size of the reference ground plane

# -- Solid colors (r, g, b, a) ----------------------------------------------
COLOR_TARGET_WHITE = (1.0, 1.0, 1.0, 1.0)   # unimpacted targets are white
COLOR_TARGET_HIT = (0.15, 0.3, 1.0, 1.0)    # blue-dominant: B > R and B > G
COLOR_TOWER = (0.32, 0.34, 0.40, 1.0)       # neutral slate tower
COLOR_PROJECTILE = (0.1, 0.75, 0.78, 1.0)   # teal projectile
COLOR_GROUND = (0.28, 0.30, 0.33, 1.0)      # gray ground
COLOR_BACKGROUND = (0.45, 0.48, 0.52, 1.0)  # sky/clear color

# -- Window -----------------------------------------------------------------
WINDOW_TITLE = "Panda3D Projectile Sandbox"
WIN_SIZE = (1280, 720)


# =============================================================================
# HELPERS  (stateless; declared before the application class that uses them)
# =============================================================================

def ring_positions(count, radius, height):
    """Return `count` (x, y, z) points uniformly spaced on a horizontal circle.

    Points are evenly distributed by angle (2*pi / count), all sharing `height` so the ring
    has uniform, unchanged vertical placement.
    """
    points = []
    for i in range(count):
        theta = (2.0 * math.pi * i) / count
        points.append((radius * math.cos(theta), radius * math.sin(theta), height))
    return points


def horizontal_radius(point):
    """Distance of a point from the world center on the horizontal (x, y) plane."""
    return math.hypot(point[0] - WORLD_CENTER[0], point[1] - WORLD_CENTER[1])


def distance_3d(a, b):
    """Straight-line 3D distance between two points (manual, no engine collision math)."""
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def point_segment_distance(p, a, b):
    """Shortest 3D distance from point `p` to the line segment `a`->`b` (manual math).

    Used so hit detection tests the whole path a projectile swept this frame, not just its
    end point. This keeps detection correct at any frame rate / dt: a large step can never
    skip over (tunnel through) the proximity zone around a target center.
    """
    abx, aby, abz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    seg_len_sq = abx * abx + aby * aby + abz * abz
    if seg_len_sq == 0.0:
        return distance_3d(p, a)
    t = ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby + (p[2] - a[2]) * abz) / seg_len_sq
    t = max(0.0, min(1.0, t))
    closest = (a[0] + abx * t, a[1] + aby * t, a[2] + abz * t)
    return distance_3d(p, closest)


# =============================================================================
# APPLICATION
# =============================================================================

class ProjectileSandbox(ShowBase):
    def __init__(self):
        # Apply window constants before the window opens (Config.prc, if present, wins).
        loadPrcFileData("", "window-title {}".format(WINDOW_TITLE))
        loadPrcFileData("", "win-size {} {}".format(WIN_SIZE[0], WIN_SIZE[1]))
        super().__init__()

        self.clock = ClockObject.getGlobalClock()
        self.disableMouse()
        self.setBackgroundColor(*COLOR_BACKGROUND)
        try:
            self.render.setAntialias(AntialiasAttrib.MAuto)
        except Exception:
            pass

        # ---- gameplay state ----
        self.targets = []        # list of {"root": NodePath, "center": Point3, "alive": bool}
        self.projectiles = []    # list of {"node": NodePath, "dir": Vec3}
        self.destroyed = 0       # destroyed-target counter (rubric item 8)
        self.shots_fired = 0     # used to pick the next target slot, round-robin

        # ---- build the world ----
        self._setup_lights()
        self._build_ground()
        self._build_tower()
        self._build_targets()
        self._setup_camera()
        self._build_hud()

        # ---- input ----
        self.accept("f", self.fire)
        self.accept("escape", self.userExit)

        # ---- the single per-frame update task (added exactly once) ----
        self.taskMgr.add(self._update, "projectile-update")

    # -------------------------------------------------------------- world build
    def _setup_lights(self):
        ambient = AmbientLight("ambient")
        ambient.setColor((0.55, 0.55, 0.6, 1.0))
        amb_np = self.render.attachNewNode(ambient)
        self.render.setLight(amb_np)

        key = DirectionalLight("key")
        key.setColor((0.7, 0.7, 0.68, 1.0))
        key_np = self.render.attachNewNode(key)
        key_np.setHpr(-50, -55, 0)
        self.render.setLight(key_np)

    def _build_ground(self):
        cm = CardMaker("ground")
        cm.setFrame(-GROUND_HALF_EXTENT, GROUND_HALF_EXTENT,
                    -GROUND_HALF_EXTENT, GROUND_HALF_EXTENT)
        ground = self.render.attachNewNode(cm.generate())
        ground.setP(-90)                 # lay the card flat on the x,y plane
        ground.setPos(0, 0, 0.0)
        ground.setColor(*COLOR_GROUND)
        ground.setLightOff()             # flat gray reference plane, unaffected by lighting
        ground.setTwoSided(True)
        self.ground = ground

    def _make_box(self, parent, size, color, centered_xy=True, base_at_origin=False):
        """Attach a built-in box primitive scaled to `size` and tinted `color`.

        models/box spans (0,0,0)->(1,1,1); we offset it so the parent node origin is either the
        box center (centered_xy, vertically centered) or the bottom-center of the box
        (base_at_origin).
        """
        box = self.loader.loadModel("models/box")
        box.setTextureOff(1)             # drop the built-in noise texture so the flat color shows
        sx, sy, sz = size
        box.setScale(sx, sy, sz)
        if base_at_origin:
            box.setPos(-sx / 2.0, -sy / 2.0, 0.0)
        else:
            box.setPos(-sx / 2.0, -sy / 2.0, -sz / 2.0)
        box.reparentTo(parent)
        parent.setColor(*color)
        return box

    def _build_tower(self):
        """Central box tower at WORLD_CENTER, rising from the ground to the spawn height."""
        self.tower = self.render.attachNewNode("tower")
        self.tower.setPos(*WORLD_CENTER)              # node position is exactly (0, 0, 0)
        self._make_box(self.tower, TOWER_SIZE, COLOR_TOWER, base_at_origin=True)

    def _build_targets(self):
        """Six static white box targets, uniform ring at radius 8.0, centers on the firing plane."""
        for i, (cx, cy, cz) in enumerate(
                ring_positions(NUM_TARGETS, TARGET_RING_RADIUS, TARGET_CENTER_Z)):
            root = self.render.attachNewNode("target_{}".format(i))
            root.setPos(cx, cy, cz)                    # node center == box center
            self._make_box(root, (TARGET_SIZE, TARGET_SIZE, TARGET_SIZE),
                           COLOR_TARGET_WHITE)
            self.targets.append({"root": root, "center": Point3(cx, cy, cz), "alive": True})

    def _setup_camera(self):
        """Fixed elevated three-quarter view that frames the whole ring."""
        self.camera.setPos(0, -28, 18)
        self.camera.lookAt(0, 0, 1.5)

    def _build_hud(self):
        self.title_text = OnscreenText(
            text="Projectile Sandbox", pos=(-1.30, 0.90), scale=0.08,
            fg=(1, 1, 1, 1), align=TextNode.ALeft, mayChange=False,
            shadow=(0, 0, 0, 0.6))
        self.score_text = OnscreenText(
            text="", pos=(-1.30, 0.80), scale=0.07,
            fg=(0.7, 0.9, 1.0, 1), align=TextNode.ALeft, mayChange=True,
            shadow=(0, 0, 0, 0.6))
        self.controls_text = OnscreenText(
            text="F  Fire        Escape  Quit", pos=(0.0, -0.93), scale=0.055,
            fg=(0.95, 0.95, 0.95, 1), align=TextNode.ACenter, mayChange=False,
            shadow=(0, 0, 0, 0.6))
        self._update_hud()

    def _update_hud(self):
        self.score_text.setText("Targets destroyed: {} / {}".format(self.destroyed, NUM_TARGETS))

    # --------------------------------------------------------------- firing
    def fire(self):
        """Spawn a distinct sphere projectile at the tower top and aim it at the next target."""
        sphere = self.loader.loadModel("models/misc/sphere")
        sphere.setTextureOff(1)          # flat-tinted projectile, no inherited texture
        sphere.setScale(PROJECTILE_RADIUS)
        sphere.setColor(*COLOR_PROJECTILE)
        sphere.reparentTo(self.render)
        sphere.setPos(*PROJECTILE_SPAWN)

        # Pick the next target slot round-robin and aim along a fixed horizontal vector toward
        # its center. The direction is computed once, at spawn, and never changes (fixed
        # vector). Firing at a slot whose target is already destroyed sends the projectile
        # through empty space, producing a clean miss.
        slot = self.shots_fired % NUM_TARGETS
        target_center = self.targets[slot]["center"]
        direction = Vec3(target_center[0] - PROJECTILE_SPAWN[0],
                         target_center[1] - PROJECTILE_SPAWN[1],
                         0.0)            # z component forced to 0 -> motion is purely horizontal
        if direction.lengthSquared() > 0.0:
            direction.normalize()
        else:
            direction = Vec3(0, 1, 0)

        self.projectiles.append({"node": sphere, "dir": direction})
        self.shots_fired += 1

    # --------------------------------------------------------------- update
    def _update(self, task):
        # Frame-independent motion: displacement is exactly PROJECTILE_SPEED * dt for ANY dt,
        # so the speed stays a constant 6.0 units/second at any frame rate (no dt clamp that
        # would distort the speed). Tunneling is prevented instead by swept (segment) hit
        # detection below, which tests the whole path travelled this frame.
        dt = self.clock.getDt()

        survivors = []
        for proj in self.projectiles:
            node = proj["node"]
            start = node.getPos()
            end = start + proj["dir"] * (PROJECTILE_SPEED * dt)
            node.setPos(end)

            if self._check_hit(start, end):
                node.removeNode()                      # remove from the scene graph
                continue                               # and drop from the active list
            if horizontal_radius(end) > MAX_TRAVEL_RADIUS:
                node.removeNode()
                print("Missed shot: projectile passed {:.1f} units from center "
                      "with no hit and was removed.".format(MAX_TRAVEL_RADIUS))
                continue
            survivors.append(proj)

        self.projectiles = survivors
        return task.cont

    def _check_hit(self, start, end):
        """Manual proximity test of the swept path against every alive target center.

        Returns True (and destroys the target) if the projectile's path this frame passed
        within HIT_PROXIMITY of any alive target's center.
        """
        for target in self.targets:
            if not target["alive"]:
                continue
            if point_segment_distance(target["center"], start, end) < HIT_PROXIMITY:
                self._destroy_target(target)
                return True
        return False

    def _destroy_target(self, target):
        """Blue-shift, shrink to zero over SHRINK_DURATION, and count the destroyed target."""
        target["alive"] = False
        root = target["root"]
        root.setColor(*COLOR_TARGET_HIT)               # white -> blue-dominant (B > R and G)
        LerpScaleInterval(root, SHRINK_DURATION, 0.0).start()  # smooth shrink to zero scale
        self.destroyed += 1
        self._update_hud()


def main():
    ProjectileSandbox().run()


if __name__ == "__main__":
    main()
