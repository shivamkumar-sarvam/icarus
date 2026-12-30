# Rooftop drone show

A 3D model of the CMH Road rooftop in Indranagar and the street around it, with 120 drones flying a 202-second light show: globe, chakra, bird, lotus, SARVAM, double helix.

![The dashboard during a gust: a cube of 32 lit drones over the rooftops, the command log and the wind controls](docs/img/gust.jpg)

| Red heart in Gazebo | Terrace in the browser |
|---|---|
| ![A red heart of drones above the rooftops at dusk](docs/img/gz_heart.jpg) | ![The terrace at sunset](docs/img/terrace.jpg) |

A longer guide with a demo script is in `docs/guide.html`; open it in a browser.

This folder stands on its own: it does not use the Icarus agent, Drone API, ArduPilot or MAVLink, and changes nothing outside itself.

**Build first.** The 3D models, light maps and worlds (about 325 MB) are generated, so they are not in git. `./run_swarm.sh` builds them on its first start. To use only the browser page, run `./build.sh` once. Either takes about 3 minutes and needs Python 3 with numpy, scipy and Pillow, and a C++ compiler.

## See it in a browser

```bash
cd web && python3 -m http.server 8771 --bind 127.0.0.1
```

Then open http://127.0.0.1:8771. Drag to look, scroll to zoom, W A S D to move.

## Fly the swarm in Gazebo, by command, in wind

```bash
./run_swarm.sh --gui
```

This opens Gazebo with 32 drones on the roof, and a live control page at http://127.0.0.1:8780. Leave out `--gui` to use only the page. Stop with Ctrl+C.

Try: `Make a cube and spin it`, `Drones se ek heart banao, red`, `star, tricolour`, `wave`, `ruko`, `continue`, `bring them home`. Shapes: cube, sphere, pyramid, heart, star, chakra, helix, ring, wave. Then move the wind slider, send a gust, or untick "Drones correct for wind".

| Part | File | Job |
|---|---|---|
| Director | `swarm/director.py` | Turns a sentence into tool calls; reads why a check failed and tries again. A rule-based stand-in for the AI. |
| Tools | `swarm/server.py` | The live page, and the same tools over MCP at `http://127.0.0.1:8780/mcp` for Sarvam Code or another agent |
| Coordinator | `swarm/coordinator.py` | Who goes where, the safety check, one flight script per drone, and changing the show as wind rises |
| Flight | `gazebo/plugin/SwarmFlight.cc` | Runs in Gazebo's physics 500 times a second: wind, drag, motors, battery, and each drone's flight controller |

**How it adapts.** Each drone works out the wind from the push its motors cannot explain, and leans to cancel it. The coordinator only sees what the drones measure: from 7 m/s it spreads the shape and slows it, from 10.5 slows it more, and from 14 brings everyone home. These limits are at the top of `coordinator.py`.

**Safety rules.** No plan flies without passing its check: 2.3 m planned gap (2.0 m rule plus margin), 5 m/s across, 2.5 up, 1.5 down, 50% battery to take off, home at 30%. Speeds, lean and battery follow Icarus `config/safety/v1.yaml`; the height limit does not, because this show starts on a roof. Stop goes straight to the coordinator, not through the director.

**What is simulated, and what is not.** The drone is a placeholder: 1.3 kg, with estimated drag, motors and battery. The flight controller is ours and stands where ArduPilot would be; ArduPilot, MAVLink and radio links are not in this version. Wind does not bend around buildings.

Check that every shape can get home in any mode, without Gazebo: `. gazebo/env.sh; python3 swarm/test_landing.py`. When wind or battery forces a return, the planner spreads the shape first if the way home is tight, and may give up the planning margin but never plans closer than 2.05 m. In 17 m/s wind the drones themselves came as close as 1.7 m on one landing.

Test it with the swarm running: `. gazebo/env.sh; python3 swarm/rehearse.py wind` (or `home`).

## Set up on another computer

You need Gazebo **Harmonic** (gz-sim 8) with its Python bindings, numpy, scipy, Pillow, cmake and a C++ compiler.

- **Mac or Linux, with micromamba or conda.** On a Mac, run `xcode-select --install` first if there is no compiler.
  `micromamba create -n gz -c conda-forge gz-sim=8.16 gz-sim-python=8.16 gz-transport13-python gz-msgs10-python python=3.12 numpy scipy pillow cmake cxx-compiler`, then `micromamba activate gz`.
- **Ubuntu 24.04 with Gazebo from its own apt packages** (not tested by us): install `gz-harmonic python3-gz-transport13 python3-gz-msgs10 python3-numpy python3-scipy python3-pil cmake g++ netcat-openbsd`.

Then run `./run_swarm.sh --gui`. The first run builds the street and compiles the flight plugin. Windows is not supported.

`gazebo/env.sh` uses a Gazebo copy in `.gazebo/` if there is one, then the active conda environment, then whatever `gz` is on the path.

## The older 120-drone show in Gazebo

Run `gazebo/run_gazebo.sh dusk`, then in a second terminal `. gazebo/env.sh; python3 gazebo/fly_show.py`. It moves drones along fixed paths, with no physics or wind.

## How the look is made

| Technique | Browser | Gazebo | File |
|---|---|---|---|
| Leaves cut from the rooftop photos; colour, bump and roughness for every surface | yes | yes | `generator/photo/`, `generator/pbr.py` |
| Real relief: roof tiles, worn parapet, uneven floor tiles, sagging umbrellas | yes | yes | `generator/world.py`, `generator/meshkit.py` |
| Ray-traced light with bounces and ambient occlusion, worked out once for sunset and once for dusk | yes, blends between them | yes, one per world | `generator/bake.cc`, `generator/light.py` |
| Distance haze | live | painted in, as seen from the roof | `web/stage.js`, `light.py` |
| Steam, dust, blown leaves | yes, follow the wind | yes, fixed gentle drift | `stage.js`, `make_gazebo.py` |
| Glossy car paint, reflections, close-up shadowing, glow, lens and film finish, swaying leaves | yes | no | `web/stage.js` |

The light is baked, so after moving a building or tree run `./build.sh` again (about 3 minutes). For a quick look, `cd generator && python3 world.py --web --fast`.

## Use your own drone

`build.sh` generates the drone from `generator/drone.py`, so change it there, or remove that step and put your own files at `gazebo/models/show_drone/meshes/drone.glb` (metres, Z up, nose along +X) and `web/drone.glb` (same shape, Y up). The current one is a placeholder. The light is the `led` visual. For the flying swarm, also set its mass and inertia in `generator/make_gazebo.py` and at the top of `SwarmFlight.cc`, then rebuild the plugin.

## Change the show or the street

Edit `generator/show.py` (patterns, drone count, speed limits) or `generator/world.py` (buildings), then run `./build.sh`. It needs Python 3 with numpy, scipy and Pillow, and a C++ compiler. The show build stops with an error if drones come closer than 1.2 m, or exceed 9 m/s or 5 m/s².

## What is accurate and what is estimated

- Building outlines and road position: © OpenStreetMap contributors (ODbL).
- Heights, colours, signs and rooftop details: estimated from the photos.
- Buildings further away: real outlines, invented facades. The skyline is generic.
- The launch rooftop is assumed to be the building on the north side, directly opposite Starbucks.
- Axes: X along the road (east), Y north, Z up, metres, origin at street level in front of the launch building.

Browser rendering uses three.js (MIT, see `web/lib/LICENSE`).
