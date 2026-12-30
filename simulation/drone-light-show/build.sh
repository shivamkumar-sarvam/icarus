#!/bin/bash
# Rebuild everything (about 3 minutes, mostly the light). Needs Python 3 with numpy, scipy and Pillow, and a C++ compiler.
# For a quick look while editing: cd generator && python3 world.py --web --fast
set -e; cd "$(dirname "$0")/generator"; python3 show.py; python3 drone.py; python3 world.py; python3 make_gazebo.py; touch ../web/.built
