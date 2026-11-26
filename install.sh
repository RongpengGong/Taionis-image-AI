#!/usr/bin/env bash
# Taionis (太元) image-AI installer.
# Puts one copy of the skill in ~/.agents/skills/taionis-image-ai (the shared skills folder read by
# Codex and DeepSeek Harness) and links it into each agent's own skills folder, so one `git pull`
# updates every agent.
#
#   ./install.sh                 # install for all agents found: Claude Code, Codex, DeepSeek Harness
#   ./install.sh claude codex    # only the named agents (claude | codex | dsh)
#   ./install.sh --uninstall     # remove the links (and the shared copy if this script created it)
#
# Existing folders that are not ours are never overwritten.
set -euo pipefail

NAME="taionis-image-ai"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARED="$HOME/.agents/skills/$NAME"
CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
# bash 3.2 (macOS default) has no associative arrays
home_of() { case "$1" in claude) echo "$HOME/.claude";; codex) echo "$CODEX_DIR";; dsh) echo "$HOME/.dsh";; esac; }
# DeepSeek Harness reads ~/.agents/skills itself, so it needs no link of its own (one would list the skill twice)
dir_of()  { case "$1" in claude) echo "$HOME/.claude/skills";; codex) echo "$CODEX_DIR/skills";; dsh) echo "";; esac; }

say() { printf '%s\n' "$*"; }

uninstall() {
  for a in claude codex; do
    t="$(dir_of "$a")/$NAME"
    if [ -L "$t" ]; then rm "$t"; say "removed link $t"; fi
  done
  if [ -L "$SHARED" ]; then rm "$SHARED"; say "removed link $SHARED"; fi
  say "Done. The repository folder $SRC was left in place."
}

if [ "${1:-}" = "--uninstall" ]; then uninstall; exit 0; fi

agents="$*"
if [ -z "$agents" ]; then
  for a in claude codex dsh; do [ -d "$(home_of "$a")" ] && agents="$agents $a"; done
  [ -z "$agents" ] && agents="claude"
fi

# 1. shared copy: link ~/.agents/skills/taionis-image-ai -> this repository
mkdir -p "$(dirname "$SHARED")"
if [ "$SRC" != "$SHARED" ]; then
  if [ -L "$SHARED" ]; then ln -sfn "$SRC" "$SHARED"
  elif [ -e "$SHARED" ]; then say "! $SHARED exists and is not a link; leaving it alone"; SRC_LINK="$SHARED"
  else ln -s "$SRC" "$SHARED"; fi
fi
TARGET="${SRC_LINK:-$SRC}"
SRC_LINK="${SRC_LINK:-}"
say "skill source: $TARGET"

# 2. per-agent links
for a in $agents; do
  case "$a" in claude|codex|dsh) ;; *) say "! unknown agent '$a' (use claude, codex or dsh)"; continue;; esac
  d="$(dir_of "$a")"
  if [ -z "$d" ]; then say "ok       $a: reads $SHARED directly"; continue; fi
  mkdir -p "$d"
  t="$d/$NAME"
  if [ -L "$t" ]; then ln -sfn "$TARGET" "$t"; say "updated  $a: $t"
  elif [ -e "$t" ]; then say "! $t exists and is not a link; leaving it alone"
  else ln -s "$TARGET" "$t"; say "linked   $a: $t"; fi
done

# 3. Python dependencies (only describe/probe/compare need them)
PY="$(command -v python3 || true)"
if [ -n "$PY" ]; then
  if ! "$PY" -c 'import PIL, numpy, scipy' 2>/dev/null; then
    say "installing Python packages: Pillow numpy scipy"
    "$PY" -m pip install --user -q -r "$SRC/requirements.txt" || say "! pip failed; run: $PY -m pip install -r $SRC/requirements.txt"
  fi
else
  say "! python3 not found; install Python 3.9+"
fi

# 4. local OCR helper (macOS Vision) for models that cannot view images
if [ "$(uname)" = "Darwin" ]; then
  if command -v swiftc >/dev/null; then
    mkdir -p "$SRC/scripts/.bin"
    swiftc -O "$SRC/scripts/ocr.swift" -o "$SRC/scripts/.bin/ocr" 2>/dev/null && say "built local OCR helper" \
      || say "! could not build the OCR helper; describe.py will retry on first use"
  else
    say "! swiftc not found: run 'xcode-select --install' to enable local OCR for text-only models"
  fi
fi

say ""
say "Installed. Next: python3 \"$TARGET/scripts/ai_session.py\" doctor"
say "Invoke: Claude Code /$NAME · Codex \$$NAME · DeepSeek Harness: mention $NAME or ask to redraw a figure in Illustrator"
