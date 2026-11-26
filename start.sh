#!/bin/sh
cd "$(dirname "$0")"
python3 -c "import pypdf" 2>/dev/null || python3 -m pip install --quiet pypdf
exec python3 server.py "$@"
