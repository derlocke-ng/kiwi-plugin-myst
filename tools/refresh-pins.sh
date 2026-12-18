#!/usr/bin/env bash
# Show the pinned Mysterium node release and the newest one upstream, with its
# digest. Changes nothing: a newer node is pinned by hand after a run on the dev
# VM (a wallet read and one connection), noted in the changelog.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
repo=docker.io/mysteriumnetwork/myst
pinned=$(grep -o 'myst:[0-9.]*-alpine' module/containers/tunnel/Containerfile | cut -d: -f2)
newest=$(skopeo list-tags "docker://$repo" | python3 -c '
import json, re, sys
tags = [t for t in json.load(sys.stdin)["Tags"] if re.fullmatch(r"\d+\.\d+\.\d+-alpine", t)]
print(max(tags, key=lambda t: tuple(map(int, t.split("-")[0].split(".")))))')
digest=$(skopeo inspect --raw "docker://$repo:$newest" | sha256sum | cut -d' ' -f1)
echo "pinned  $pinned"
echo "newest  $newest  $repo:$newest@sha256:$digest"
