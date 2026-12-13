#!/bin/sh
set -eu
pip install --no-cache-dir -r requirements-dev.txt
TEST_DATABASE_URL="${DATABASE_URL%/*}/taller_test" python -m pytest -q -p no:cacheprovider
