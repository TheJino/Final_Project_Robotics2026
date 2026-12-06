#!/bin/bash
# Build CPFA-ARGoS against the system ARGoS install.
# Usage: ./build.sh [Release|Debug] [jobs]
# Default is Release (faster for batch experiments). Pass Debug for dev.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

BUILD_TYPE="${1:-Release}"
JOBS="${2:-$(nproc)}"

mkdir -p build
cd build

ARGOS_DIR_ARG=()
if [[ -f /usr/local/share/argos3/cmake/ARGoSConfig.cmake ]]; then
  ARGOS_DIR_ARG=(-DARGoS_DIR=/usr/local/share/argos3/cmake)
fi

echo "Configuring with CMAKE (BUILD_TYPE=${BUILD_TYPE})..."
cmake -DBUILD_EVOLVER=NO -DCMAKE_BUILD_TYPE="${BUILD_TYPE}" "${ARGOS_DIR_ARG[@]}" ..

echo "Building with ${JOBS} jobs..."
cmake --build . -j"${JOBS}"

echo "Finished. Libraries are in build/source/CPFA/"
