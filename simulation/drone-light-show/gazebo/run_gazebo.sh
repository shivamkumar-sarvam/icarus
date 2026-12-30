#!/bin/bash
# Usage: ./run_gazebo.sh [dusk|sunset]   Starts Gazebo with the rooftop world. Then run fly_show.py in another terminal.
cd "$(dirname "$0")" || exit 1
. ./env.sh
command -v gz >/dev/null || { echo "Gazebo (gz) is not installed or not on PATH."; exit 1; }
W="worlds/cmh_${1:-dusk}.sdf"
if [ "$(uname)" = Darwin ]; then            # macOS needs the server and window as separate processes
  gz sim -s -r "$W" & S=$!; trap 'kill $S 2>/dev/null' EXIT; sleep 4; gz sim -g
else exec gz sim -r "$W"; fi
