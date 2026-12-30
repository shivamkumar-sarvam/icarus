#!/bin/bash
# Starts Gazebo with 32 flying drones, the swarm coordinator and the live page.   ./run_swarm.sh [--gui] [--sunset]
cd "$(dirname "$0")" || exit 1; . gazebo/env.sh; GUI=; W=dusk; for a in "$@"; do case $a in --gui) GUI=1;; --sunset) W=sunset;; *) echo "Unknown option $a"; exit 1;; esac; done
command -v gz >/dev/null || { echo "Gazebo is not installed. See README.md."; exit 1; }
python3 -c "import numpy, scipy, gz.transport13, gz.msgs10" 2>/dev/null || { echo "Python needs numpy, scipy and the Gazebo Harmonic bindings (gz.transport13, gz.msgs10). See README.md."; exit 1; }
python3 -c "import PIL" 2>/dev/null || [ -e web/.built ] || { echo "The first start builds the street, which needs Pillow. See README.md."; exit 1; }
[ -e web/.built ] || { echo "First start: building the street and its light. This takes about 3 minutes."; ./build.sh || exit 1; }
if [ ! -e gazebo/plugin/build/libSwarmFlight.dylib ] && [ ! -e gazebo/plugin/build/libSwarmFlight.so ]; then (cd gazebo/plugin && cmake -B build ${GZENV:+-DCMAKE_PREFIX_PATH="$GZENV"} -DCMAKE_BUILD_TYPE=Release && cmake --build build) || exit 1; fi
if nc -z 127.0.0.1 8780 2>/dev/null; then echo "The swarm is already running: http://127.0.0.1:8780"; exit 1; fi
mkdir -p logs; P=(); trap 'trap - EXIT INT TERM; for p in "${P[@]}"; do kill "$p" 2>/dev/null; done; sleep 1; for p in "${P[@]}"; do kill -9 "$p" 2>/dev/null; done' EXIT; trap 'exit 0' INT TERM
gz sim -s -r -v 2 "gazebo/worlds/swarm_$W.sdf" > logs/gazebo.log 2>&1 & P+=($!)
python3 swarm/server.py > logs/swarm.log 2>&1 & S=$!; P+=($S)
if [ -n "$GUI" ]; then gz sim -g > logs/gui.log 2>&1 & P+=($!); fi
sleep 2; echo "Live page: http://127.0.0.1:8780    Stop with Ctrl+C.    Logs: logs/"; wait $S
