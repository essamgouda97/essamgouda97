#!/usr/bin/env bash
set -euo pipefail

# Publishes essamgouda97 profile repo, bokralabs/.github org profile,
# updates GitHub bio, and cleans up repo descriptions & topics.
# Requires: gh auth status (logged in with repo, user, workflow scopes).

gh auth status >/dev/null

echo "==> 1. Publishing essamgouda97/essamgouda97..."
if ! gh repo view essamgouda97/essamgouda97 >/dev/null 2>&1; then
  gh repo create essamgouda97/essamgouda97 \
    --public \
    --description "Essam Gouda's GitHub profile — synced with egouda.xyz" \
    --homepage "https://egouda.xyz"
fi
git -C /home/egouda/workspace/essamgouda97 remote set-url origin git@github.com:essamgouda97/essamgouda97.git 2>/dev/null \
  || git -C /home/egouda/workspace/essamgouda97 remote add origin git@github.com:essamgouda97/essamgouda97.git
git -C /home/egouda/workspace/essamgouda97 push -u origin main

echo "==> 2. Publishing bokralabs/.github..."
if ! gh repo view bokralabs/.github >/dev/null 2>&1; then
  gh repo create bokralabs/.github \
    --public \
    --description "Bokra Labs GitHub organization profile" \
    --homepage "https://bokralabs.com"
fi
git -C /home/egouda/workspace/bokralabs-dot-github remote set-url origin git@github.com:bokralabs/.github.git 2>/dev/null \
  || git -C /home/egouda/workspace/bokralabs-dot-github remote add origin git@github.com:bokralabs/.github.git
git -C /home/egouda/workspace/bokralabs-dot-github push -u origin main

echo "==> 3. Updating GitHub user bio & profile fields..."
gh api --method PATCH /user \
  -f name="Essam Gouda" \
  -f blog="https://egouda.xyz" \
  -f company="@bokralabs" \
  -f location="Canada" \
  -f bio="ML engineer in Canada. Building whole systems at @bokralabs — from the server in my house to the app on your phone." >/dev/null

echo "==> 4. Updating repository descriptions, homepages, and topics..."
gh repo edit essamgouda97/egoudaxyz \
  --description "Essam Gouda's bilingual site and blog — plain HTML, CSS, and ASCII art." \
  --homepage "https://egouda.xyz" \
  --add-topic personal-website,blog,ascii-art,bilingual,arabic,static-site

gh repo edit bokralabs/mizan \
  --add-topic egypt,civic-tech,open-data,ai-agents,transparency

gh repo edit bokralabs/estimation-arena \
  --add-topic self-play,reinforcement-learning,card-game,leaderboard,pytorch

gh repo edit bokralabs/arch-actions \
  --add-topic c4-model,architecture,ast,github-actions,python

echo "==> Done! All automated GitHub sync updates are live."
