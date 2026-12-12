#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PREFIX="$ROOT/install"
JOBS="${JOBS:-4}"
mkdir -p "$ROOT/build/deps" "$PREFIX"
for dependency in eventpp simdjson; do
    source_dir="$ROOT/build/deps/$dependency-master"
    if [[ ! -d "$source_dir" ]]; then
        tar xzf "$ROOT/docker/build/install/$dependency/$dependency-master.tar.gz" -C "$ROOT/build/deps"
    fi
    cmake -S "$source_dir" -B "$source_dir/build" \
        -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib \
        -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF
    cmake --build "$source_dir/build" --parallel "$JOBS"
    cmake --install "$source_dir/build"
done
cmake -S "$ROOT/infra-controller" -B "$ROOT/infra-controller/build" -DCMAKE_PREFIX_PATH="$PREFIX"
cmake --build "$ROOT/infra-controller/build" --parallel "$JOBS"
cmake --install "$ROOT/infra-controller/build"
for component in unit-manager node/test; do
    cmake -S "$ROOT/$component" -B "$ROOT/$component/build" -DCMAKE_PREFIX_PATH="$PREFIX"
    cmake --build "$ROOT/$component/build" --parallel "$JOBS"
done
echo "Build complete: unit-manager/build/unit_manager and node/test/build/test"
