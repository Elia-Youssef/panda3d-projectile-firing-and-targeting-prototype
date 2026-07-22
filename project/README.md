A compact Panda3D sandbox for deterministic projectile spawning, fixed-vector motion,
manual target proximity checks, impact feedback, and bounded cleanup. Press `F` to launch a
cyan sphere from the central tower toward one of six evenly spaced targets. A successful hit
shrinks and recolors the target, while missed shots are removed after leaving the arena.

![Projectiles travelling toward six radial targets](docs/images/projectiles-in-flight.png)

## Highlights

- Exactly six static targets arranged at an eight-unit radius around a central box tower.
- A distinct projectile is spawned at `(0, 0, 2)` for every accepted `F` press.
- Frame-rate-independent movement at six world units per second.
- Manual distance-based hit detection with no Panda3D collision handlers.
- Animated 0.4-second target destruction and an exact destroyed-target counter.
- Automatic cleanup for impacts and projectiles travelling beyond fifteen units.
- Procedural box and sphere presentation with no downloaded runtime assets.

## Requirements and launch

From the repository root:

```bash
python -m pip install -r requirements.txt
python main.py
```

The verified runtime is Python 3 with Panda3D 1.10.16.

## Controls

| Input | Action |
| --- | --- |
| `F` | Fire a projectile toward the next available target |
| `Esc` | Quit cleanly |

## Verification

The repository includes deterministic static, logic, and visual capture tools:

```bash
python -B ../tests/test_static.py
python -B ../tests/test_logic.py
python -B ../tests/capture.py
```

## Project structure

```text
main.py            Runnable Panda3D application and gameplay constants
requirements.txt  Pinned Panda3D dependency
docs/images/      Curated gameplay screenshots
../tests/test_static.py      Source and configuration checks
../tests/test_logic.py       Projectile, hit, miss, and cleanup behavior checks
../tests/capture.py          Offscreen visual capture utility
LICENSE                   MIT License
```

## Scope

This prototype intentionally focuses on firing, targeting, impact, and cleanup. It does not
include weapons, ammunition, enemies, scoring beyond destroyed targets, imported art, audio,
network services, or saved progression.


## License

The original source code and documentation are available under the [MIT License](../LICENSE). Third-party assets, where present, retain the terms recorded in `THIRD_PARTY_NOTICES.md`.
