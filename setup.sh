#!/usr/bin/env bash
# Install this repo as a Claude Code skill on Linux, macOS, or Git Bash on Windows.
# Creates a symlink: ~/.claude/skills/track-3d -> <this repo>
set -euo pipefail

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
SKILLS_DIR="$HOME/.claude/skills"
TARGET="$SKILLS_DIR/track-3d"

mkdir -p "$SKILLS_DIR"

if [ -L "$TARGET" ]; then
    existing="$(readlink "$TARGET")"
    if [ "$existing" = "$SCRIPT_DIR" ]; then
        echo "Already installed: $TARGET -> $SCRIPT_DIR"
        exit 0
    fi
    echo "Replacing symlink (was -> $existing)"
    rm "$TARGET"
elif [ -e "$TARGET" ]; then
    echo "Error: $TARGET exists and is not a symlink. Remove it manually if you're sure." >&2
    exit 1
fi

ln -s "$SCRIPT_DIR" "$TARGET"
echo "Installed: $TARGET -> $SCRIPT_DIR"
echo "Restart Claude Code (or start a fresh session) to pick up the skill."
