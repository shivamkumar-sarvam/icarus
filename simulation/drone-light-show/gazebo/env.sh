# Points this shell at Gazebo. Source it; it changes nothing outside this shell.
# Uses the copy in .gazebo if there is one, then an active conda environment, then whatever gz is on PATH.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)"; GZENV="$ROOT/.gazebo/root/envs/gz"
if [ -x "$GZENV/bin/gz" ]; then export PATH="$GZENV/bin:$PATH" CONDA_PREFIX="$GZENV"; elif [ -n "$CONDA_PREFIX" ] && [ -x "$CONDA_PREFIX/bin/gz" ]; then GZENV="$CONDA_PREFIX"; else GZENV=; fi; export GZENV
export GZ_SIM_RESOURCE_PATH="$ROOT/gazebo/models" GZ_SIM_SYSTEM_PLUGIN_PATH="$ROOT/gazebo/plugin/build" GZ_IP=127.0.0.1 GZ_PARTITION="${GZ_PARTITION:-rooftop}"
if [ -n "$GZENV" ]; then for f in "$GZENV"/etc/conda/activate.d/libgz-rendering*_activate.sh; do [ -f "$f" ] && . "$f"; done; fi
