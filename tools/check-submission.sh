#!/usr/bin/env bash
# GoldenNote - Validate only the fetched pull request revision.
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
[[ "$NUMBER" =~ ^[0-9]+$ && "$HEAD_SHA" =~ ^[0-9a-f]{40}$ ]]
git fetch --no-tags --filter=blob:limit=1048577 origin "refs/pull/$NUMBER/head"
test "$(git rev-parse FETCH_HEAD)" = "$HEAD_SHA"
make build/inspect
python3 tools/catalogue.py --pr "$HEAD_SHA"
