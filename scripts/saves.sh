#!/usr/bin/env bash
# Keep saves on the `saves` branch as text files (D-041). Cloud containers are wiped, so `push` runs after
# every committed turn. Each named run (D-149) is its own file, so several games can play at once from
# different threads: the run `main` is pantheon.sql (Ddraig's game), any other run is runs/<run>.sql, and
# a run's game page link, data/page.url, travels beside it as pantheon.url or runs/<run>.url.
#
#   scripts/saves.sh pull [--run <name>]   load a run's save (default: the run loaded here, else main)
#   scripts/saves.sh pull ... --discard    the same, giving up turns here that were never pushed
#   scripts/saves.sh push [--run <name>]   save this run; only its own files change on the branch
#   scripts/saves.sh list                  every run on the branch, its last save and its page
#
# `pull` also writes data/runs.json, {"current": <run>, "runs": [every run, main first]}, which the table
# thread sends to the one Table page as doc game/runs (M5.S1, D-151). `runs` and `screen` are that page's
# own doc names, so no run may take them.
#
# `pull` of a new run also writes data/past.json: the characters of the other runs who died for good or were
# retired, which the new-character form offers (D-179). It reads text copies of their saves and changes none.
# Every `pull` drops the old list first, so a stale one is never offered.
#
# `pull` records the run in data/.run, and `push` refuses another run's name, so one game never
# overwrites another. An existing local save is moved aside as a .bak first, never overwritten (GAME-05).
# Never touches the working branch.
#
# `pull` stops when the save here has turns that were never pushed (data/.base holds the save as last pulled
# or pushed), because loading the branch's older copy would drop them from play (D-158).
#
# `push` stops when the branch's copy of this run is not the one this save was loaded from or last pushed
# (data/.branch), because another thread has pushed turns that a push from here would replace (D-159).
set -euo pipefail
cd "$(dirname "$0")/.."
DUMP=data/pantheon.sql
DB=data/pantheon.db
RUN_FILE=data/.run
BASE=data/.base
BRANCH=data/.branch
PAGE=data/page.url
RUNS_JSON=data/runs.json
PAST=data/past.json
mkdir -p data

usage() {
  echo "usage: scripts/saves.sh pull|push [--run <name>] | pull [--run <name>] --discard | list" >&2
  exit 2
}

# Returns 0 when fetched, 1 when the remote has no saves branch, 3 when the remote could not be reached.
fetch() {
  local code
  for wait in 2 4 8 16; do
    git fetch -q origin "+refs/heads/saves:refs/remotes/origin/saves" 2>/dev/null && return 0
    code=0
    git ls-remote --exit-code --heads origin saves >/dev/null 2>&1 || code=$?
    [ "$code" = 2 ] && return 1  # ls-remote exits 2 only when the branch is missing.
    sleep "$wait"
  done
  return 3
}

# The branch path of a run's save (.sql) or page link (.url).
path_of() {
  if [ "$1" = main ]; then echo "pantheon.$2"; else echo "runs/$1.$2"; fi
}

# Every run's name, one a line: main first, then the rest in order. Run names never need JSON escaping.
run_names() {
  {
    git ls-tree -r --name-only refs/remotes/origin/saves 2>/dev/null | grep -E '^(pantheon|runs/[a-z0-9-]+)\.sql$' |
      sed -e 's#^runs/##' -e 's#\.sql$##' -e 's#^pantheon$#main#' || true
    echo "$1"
  } | sort -u | awk '$0 == "main" { print; next } { rest[++n] = $0 } END { for (i = 1; i <= n; i++) print rest[i] }'
}

# Write the run's file to stdout, or fail when the branch does not have it.
show() {
  git cat-file -e "refs/remotes/origin/saves:$1" 2>/dev/null && git show "refs/remotes/origin/saves:$1"
}

# List the other runs' ended characters for a new game. A run that cannot be read only leaves nobody.
ended_characters() {
  local name copies
  copies=$(mktemp -d "${TMPDIR:-/tmp}/past.XXXXXX")
  run_names "$run" | while read -r name; do
    [ "$name" = "$run" ] || show "$(path_of "$name" sql)" > "$copies/$name.sql" || rm -f "$copies/$name.sql"
  done
  uv run -q pantheon session ended "$copies" ||
    echo "The other runs' characters could not be read, so the form offers nobody from them." >&2
  rm -rf "$copies"
}

# The save here as text, hashed; fails when it cannot be read.
local_hash() {
  uv run -q pantheon session export "$DUMP.check" >/dev/null 2>&1 || { rm -f "$DUMP.check"; return 1; }
  git hash-object "$DUMP.check"
  rm -f "$DUMP.check"
}

# True when the save here has changed since it was last pulled or pushed.
unpushed() {
  local now
  [ -f "$DB" ] && [ -f "$BASE" ] && now=$(local_hash) && [ "$now" != "$(cat "$BASE")" ]
}

# The hash of a run's save on the branch as last fetched; empty when the branch has none.
branch_hash() {
  git rev-parse -q --verify "refs/remotes/origin/saves:$(path_of "$1" sql)" || true
}

# True when the branch's copy of the run is none of ours: data/.branch lists the copy this save was loaded
# from or last pushed, and any push from here whose reply never came.
moved() {
  local there
  there=$(branch_hash "$1")
  [ -n "$there" ] && [ "$there" != "$2" ] && ! grep -qxF "$there" "$BRANCH"
}

step="${1:-}"
[ $# -gt 0 ] && shift
run=""
discard=""
if [ "$step" = pull ] && [ $# -gt 0 ] && [ "${!#}" = --discard ]; then
  discard=yes
  set -- "${@:1:$#-1}"
fi
if [ "$step" = pull ] || [ "$step" = push ]; then
  if [ $# -gt 0 ]; then
    [ $# = 2 ] && [ "$1" = --run ] || usage
    run="$2"
  fi
  [ $# = 0 ] || [[ "$run" =~ ^[a-z0-9][a-z0-9-]{0,31}$ ]] || usage
  [ "$run" != runs ] && [ "$run" != screen ] || usage
  loaded=""
  [ -f "$RUN_FILE" ] && loaded="$(cat "$RUN_FILE")"
  [ -n "$run" ] || run="${loaded:-main}"
elif [ "$step" != list ] || [ $# != 0 ]; then
  usage
fi

case "$step" in
  pull)
    if [ -z "$discard" ] && unpushed; then
      echo "The save here (run ${loaded:-main}) has turns that were never pushed. Run \`scripts/saves.sh push\` first, or pull with --discard to give them up." >&2
      exit 1
    fi
    status=0
    fetch || status=$?
    if [ "$status" = 3 ]; then
      echo "Could not reach the saves branch (network or login). Not starting a new game; try again." >&2
      exit 1
    fi
    rm -f "$PAST"
    if [ "$status" = 0 ] && show "$(path_of "$run" sql)" > "$DUMP.new"; then
      mv "$DUMP.new" "$DUMP"
      uv run -q pantheon session import "$DUMP"
      branch_hash "$run" > "$BRANCH"
      local_hash > "$BASE" || rm -f "$BASE"
      if show "$(path_of "$run" url)" > "$PAGE.new"; then mv "$PAGE.new" "$PAGE"; else rm -f "$PAGE.new" "$PAGE"; fi
      grep -q character_created "$DUMP" || ended_characters # Pushed before anyone was made: still a new game.
    else
      rm -f "$DUMP.new" "$PAGE" "$BASE"
      if [ -f "$DB" ]; then
        aside="$DB.$(date -u +%Y%m%d-%H%M%S).bak"
        mv "$DB" "$aside"
        echo "Moved the local save aside to $aside."
      fi
      : > "$BRANCH"
      echo "No save for run $run yet: a new game starts here."
      [ "$status" = 1 ] || ended_characters
    fi
    echo "$run" > "$RUN_FILE"
    names=$(run_names "$run" | sed 's/.*/"&"/' | paste -sd, -)
    printf '{"current": "%s", "runs": [%s]}\n' "$run" "$names" > "$RUNS_JSON"
    echo "Run: $run"
    ;;
  push)
    if [ -n "$loaded" ] && [ "$loaded" != "$run" ]; then
      echo "This save is run $loaded, not $run; push without --run, or pull $run first." >&2
      exit 1
    fi
    [ -f "$DB" ] || { echo "No local save to push." >&2; exit 1; }
    uv run -q pantheon session export "$DUMP"
    echo "$run" > "$RUN_FILE"
    sql_blob=$(git hash-object -w "$DUMP")
    url_blob=""
    [ -f "$PAGE" ] && url_blob=$(git hash-object -w "$PAGE")
    # A save pulled before data/.branch existed starts from data/.base, which held the same copy.
    [ -f "$BRANCH" ] || cat "$BASE" > "$BRANCH" 2>/dev/null || true
    # Each try starts from the branch as it is now and changes only this run's files, so a push racing
    # another run's push is rebuilt on top of it instead of replacing it.
    for wait in 2 4 8 16 0; do
      fetch || true
      if moved "$run" "$sql_blob"; then
        echo "Not pushed: the saves branch holds newer turns of run $run than the ones this save was loaded from. Another thread has played it. The save here is untouched. \`scripts/saves.sh pull --run $run --discard\` loads the newer turns and keeps this save beside them as a .bak file." >&2
        exit 1
      fi
      parent=$(git rev-parse -q --verify refs/remotes/origin/saves || true)
      export GIT_INDEX_FILE
      GIT_INDEX_FILE="$(mktemp -u "${TMPDIR:-/tmp}/saves-index.XXXXXX")"
      if [ -n "$parent" ]; then git read-tree "$parent"; else git read-tree --empty; fi
      git update-index --add --cacheinfo "100644,$sql_blob,$(path_of "$run" sql)"
      [ -n "$url_blob" ] && git update-index --add --cacheinfo "100644,$url_blob,$(path_of "$run" url)"
      tree=$(git write-tree)
      rm -f "$GIT_INDEX_FILE"
      unset GIT_INDEX_FILE
      if [ -n "$parent" ] && [ "$(git rev-parse "$parent^{tree}")" = "$tree" ]; then
        echo "$sql_blob" | tee "$BASE" > "$BRANCH"
        echo "Save unchanged (run $run)."
        exit 0
      fi
      commit=$(git commit-tree "$tree" ${parent:+-p "$parent"} -m "save $run: $(date -u +%Y-%m-%dT%H:%MZ)")
      echo "$sql_blob" >> "$BRANCH"  # Ours even if the reply is lost after the branch took it.
      if git push -q origin "$commit:refs/heads/saves" 2>/dev/null; then
        git update-ref refs/remotes/origin/saves "$commit"
        echo "$sql_blob" | tee "$BASE" > "$BRANCH"
        echo "Saved run $run to the saves branch."
        exit 0
      fi
      [ "$wait" = 0 ] || sleep "$wait"
    done
    echo "Push failed: the save is still in $DB and $DUMP." >&2
    exit 1
    ;;
  list)
    status=0
    fetch || status=$?
    [ "$status" = 3 ] && { echo "Could not reach the saves branch." >&2; exit 1; }
    [ "$status" = 1 ] && { echo "No saves yet."; exit 0; }
    git ls-tree -r --name-only refs/remotes/origin/saves | grep -E '^(pantheon|runs/[a-z0-9-]+)\.sql$' | while read -r file; do
      name="${file%.sql}"
      name="${name#runs/}"
      [ "$name" = pantheon ] && name=main
      when=$(git log -1 --format=%cs refs/remotes/origin/saves -- "$file")
      page=$(show "$(path_of "$name" url)" 2>/dev/null || echo "no page yet")
      echo "$name  last saved $when  $page"
    done
    ;;
esac
