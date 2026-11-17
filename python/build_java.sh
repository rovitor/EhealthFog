#!/bin/bash
# Compiles src/ into build/ (used by the Python environment). Run from anywhere.
set -e
cd "$(dirname "$0")/.."
rm -rf build && mkdir -p build
find src -name "*.java" > build/sources.txt
javac -nowarn -encoding UTF-8 -cp "jars/*:jars/commons-math3-3.5/*" -d build @build/sources.txt 2>&1 | grep -v "^Note:" || true
echo "build/ ready"
