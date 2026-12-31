#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'
if [ -f settings.json ]; then
    python3 collect.py
else
    python3 collect.py --bind-latest
fi
python3 install-unix.py
echo "Open index.html to view the dashboard."
