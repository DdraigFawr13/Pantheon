#!/usr/bin/env bash
# Keep saves on the `saves` branch as text files (D-041). Cloud containers are wiped, so `push` runs after
# every committed turn. Each named run (D-149) is its own file, so several games can play at once from
# different threads: the run `main` is pantheon.sql (Ddraig's game), any other run is runs/<run>.sql, and
# a run's game page link, data/page.url, travels beside it as pantheon.url or runs/<run>.url. So does the link
# of the page that tells its story, data/story.url, as pantheon.story.url or runs/<run>.story.url (D-309 S7c):
# the Table page links to that page alone, and shows no link for a run without one.
#
#   scripts/saves.sh pull [--run <name>]   load a run's save (default: the run loaded here, else main)
#   scripts/saves.sh pull ... --discard    the same, giving up turns here that were never pushed
#   scripts/saves.sh push [--run <name>]   save this run; only its own files change on the branch
#   scripts/saves.sh list                  every run on the branch, its last save and its page
#   scripts/saves.sh delete --run <name>   put a run away: it leaves the list, and `restore` brings it back
#   scripts/saves.sh restore --run <name>  bring a deleted run back exactly as it was
#
# `pull`, `delete` and `restore` also write data/runs.json, {"current": <run>, "runs": [every run, main first],
# "deleted": [every deleted run]}, which the table thread sends to the one Table page as doc game/runs (M5.S1, D-151). `runs` and `screen` are that page's
# own doc names, so no run may take them.
#
# A run keeps its name as typed, capitals and all (D-205). Two names that differ only in capitals are the same
# run, because Windows and Mac see their files as one: every step finds the run by either spelling, and a new
# game cannot take a name that is already there in other capitals, deleted runs included.
#
# `pull` of a new run also writes data/past.json: the characters of the other runs who died for good or were
# retired, which the new-character form offers (D-179). It reads text copies of their saves and changes none.
# Every `pull` drops the old list first, so a stale one is never offered.
#
# Every `pull` writes data/had-talents.txt too: the Talents that any run's character picked, deleted runs
# included, so no unique or Legendary one of them is dealt to a new character (D-261).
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
#
# `delete` moves a run's files to deleted/<run>.sql, .url and .story.url on the branch (D-192), so nothing is lost and no
# other step sees the run: not the list, not a new game's past characters. The run loaded here is refused.
# Until it is restored its name stays taken, and `pull` and `push` refuse it, so a thread that still has it
# open cannot save it back.
set -euo pipefail
cd "$(dirname "$0")/.."
DUMP=data/pantheon.sql
DB=data/pantheon.db
RUN_FILE=data/.run
BASE=data/.base
BRANCH=data/.branch
PAGE=data/page.url
STORY=data/story.url
MAIN_STORY=https://claude.ai/artifact/38YWQkoJp5EMmx7UDXVU2W # Published before the links were kept here.
RUNS_JSON=data/runs.json
PAST=data/past.json
HAD=data/had-talents.txt
mkdir -p data

usage() {
  echo "usage: scripts/saves.sh pull|push [--run <name>] | pull [--run <name>] --discard | delete|restore --run <name> | list" >&2
  exit 2
}

# Returns 0 when fetched, 1 when the remote has no saves branch, 3 when the remote could not be reached.
fetch() {
  local code=0
  fetch_branch || code=$?
  list_files
  return "$code"
}

fetch_branch() {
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

# Every file on the branch as last fetched, one a line, kept in FILES: each step asks for it many times, and in
# a cloud container each read of git takes about 30 ms (D-229). Call this again when the branch here moves.
list_files() {
  FILES=$(git ls-tree -r --name-only refs/remotes/origin/saves 2>/dev/null) || FILES=""
}

# The branch path of a run's save (.sql), page link (.url) or story link (.story.url).
path_of() {
  if [ "$1" = main ]; then echo "pantheon.$2"; else echo "runs/$1.$2"; fi
}

# Names on stdin, one a line, without repeats: main first, then the rest in order.
main_first() {
  sort -u | awk '$0 == "main" { print; next } { rest[++n] = $0 } END { for (i = 1; i <= n; i++) print rest[i] }'
}

# Every run's name, and the run named here even before its first push. Run names never need JSON escaping.
run_names() {
  {
    grep -E '^(pantheon|runs/[A-Za-z0-9-]+)\.sql$' <<< "$FILES" |
      sed -e 's#^runs/##' -e 's#\.sql$##' -e 's#^pantheon$#main#' || true
    echo "$1"
  } | main_first
}

# Every deleted run's name.
deleted_names() {
  { grep -E '^deleted/[A-Za-z0-9-]+\.sql$' <<< "$FILES" |
    sed -e 's#^deleted/##' -e 's#\.sql$##' || true; } | main_first
}

# Names on stdin as the inside of a JSON list.
quoted() {
  sed 's/.*/"&"/' | paste -sd, -
}

# Write the run list for the Table page; $1 is the run being played.
write_runs() {
  printf '{"current": "%s", "runs": [%s], "deleted": [%s]}\n' "$1" "$(run_names "$1" | quoted)" "$(deleted_names | quoted)" > "$RUNS_JSON"
}

on_branch() {
  grep -qxF -- "$1" <<< "$FILES"
}

# The name as it is spelled on the branch, whatever capitals $1 has; a name not there yet comes back as given.
spelled() {
  local there
  there=$({ run_names main; deleted_names; } | grep -ixF -- "$1" | sed -n 1p) || true
  echo "${there:-$1}"
}

# True when the run was deleted and is not in play.
is_deleted() {
  on_branch "deleted/$1.sql" && ! on_branch "$(path_of "$1" sql)"
}

# The branch's tree ($1, a commit or nothing) with the edits on stdin: `git update-index --index-info` lines.
new_tree() {
  local index
  index="$(mktemp -u "${TMPDIR:-/tmp}/saves-index.XXXXXX")"
  if [ -n "$1" ]; then GIT_INDEX_FILE="$index" git read-tree "$1"; else GIT_INDEX_FILE="$index" git read-tree --empty; fi
  GIT_INDEX_FILE="$index" git update-index --add --index-info
  GIT_INDEX_FILE="$index" git write-tree
  rm -f "$index"
}

# An edit line for new_tree: put a blob at a path, or with no blob take the path away.
edit() {
  if [ -n "$1" ]; then printf '100644 %s\t%s\n' "$1" "$2"; else printf '0 %040d\t%s\n' 0 "$2"; fi
}

# Move a run between the runs in play and the deleted ones. $1 is the run, $2 "delete" or "restore".
move_run() {
  local wait ext parent tree commit from to blob done="Deleted" status
  [ "$2" = delete ] || done="Restored"
  for wait in 2 4 8 16 0; do
    status=0
    fetch || status=$?
    [ "$status" != 3 ] || { echo "Could not reach the saves branch. Nothing was changed; try again." >&2; return 1; }
    set -- "$(spelled "$1")" "$2"
    parent=$(git rev-parse -q --verify refs/remotes/origin/saves || true)
    from=$(path_of "$1" sql); to="deleted/$1.sql"
    [ "$2" = delete ] || { from="deleted/$1.sql"; to=$(path_of "$1" sql); }
    if ! on_branch "$from"; then
      on_branch "$to" || { echo "There is no save for run $1." >&2; return 1; }
      echo "$done run $1." # Already so, or done by a push whose reply never came.
      return 0
    fi
    if on_branch "$to"; then
      echo "Run $1 has both a save in play and a deleted one. Neither was touched." >&2
      return 1
    fi
    tree=$(
      for ext in sql url story.url; do
        from=$(path_of "$1" "$ext"); to="deleted/$1.$ext"
        [ "$2" = delete ] || { from="deleted/$1.$ext"; to=$(path_of "$1" "$ext"); }
        blob=$(git rev-parse -q --verify "$parent:$from") || continue
        edit "" "$from"
        edit "$blob" "$to"
      done | new_tree "$parent"
    )
    commit=$(git commit-tree "$tree" -p "$parent" -m "$2 $1: $(date -u +%Y-%m-%dT%H:%MZ)")
    if git push -q origin "$commit:refs/heads/saves" 2>/dev/null; then
      git update-ref refs/remotes/origin/saves "$commit"
      list_files
      echo "$done run $1."
      return 0
    fi
    [ "$wait" = 0 ] || sleep "$wait"
  done
  echo "Could not reach the saves branch. Run $1 is as it was." >&2
  return 1
}

# Write the run's file to stdout, or fail when the branch does not have it.
show() {
  on_branch "$1" && git show "refs/remotes/origin/saves:$1"
}

# Load one of the run's links ($1, url or story.url) into the file $2, or drop the last run's.
load_link() {
  if show "$(path_of "$run" "$1")" > "$2.new"; then mv "$2.new" "$2"; else rm -f "$2.new" "$2"; fi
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

# List every unique Talent a character of any run picked, deleted runs too: none is dealt again (D-261).
had_talents() {
  git grep -hoE "'talent_(chosen|swapped)'[^}]*" refs/remotes/origin/saves -- '*.sql' 2>/dev/null |
    grep -oE '"(talent|to)": "[a-z0-9_]+"' | cut -d '"' -f 4 | sort -u > "$HAD" || true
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
if [ "$step" = pull ] || [ "$step" = push ] || [ "$step" = delete ] || [ "$step" = restore ]; then
  if [ $# -gt 0 ] || [ "$step" = delete ] || [ "$step" = restore ]; then # These two always name their run.
    [ $# = 2 ] && [ "$1" = --run ] || usage
    run="$2"
  fi
  [ $# = 0 ] || [[ "$run" =~ ^[A-Za-z0-9][A-Za-z0-9-]{0,31}$ ]] || usage
  ! grep -qixE 'runs|screen' <<< "$run" || usage
  loaded=""
  [ -f "$RUN_FILE" ] && loaded="$(cat "$RUN_FILE")"
  # The run loaded here keeps its own spelling, so "ashes" is never taken for another run than "Ashes".
  if [ -z "$run" ] || grep -qixF -- "$run" <<< "$loaded"; then run="${loaded:-main}"; fi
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
    run=$(spelled "$run")
    if is_deleted "$run"; then
      echo "Run $run was deleted. \`scripts/saves.sh restore --run $run\` brings it back; a new game needs another name." >&2
      exit 1
    fi
    rm -f "$PAST"
    had_talents
    if [ "$status" = 0 ] && show "$(path_of "$run" sql)" > "$DUMP.new"; then
      mv "$DUMP.new" "$DUMP"
      uv run -q pantheon session import "$DUMP"
      branch_hash "$run" > "$BRANCH"
      local_hash > "$BASE" || rm -f "$BASE"
      load_link url "$PAGE"
      load_link story.url "$STORY"
      [ "$run" != main ] || [ -f "$STORY" ] || echo "$MAIN_STORY" > "$STORY"
      grep -q character_created "$DUMP" || ended_characters # Pushed before anyone was made: still a new game.
    else
      rm -f "$DUMP.new" "$PAGE" "$STORY" "$BASE"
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
    write_runs "$run"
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
    story_blob=""
    [ -f "$STORY" ] && story_blob=$(git hash-object -w "$STORY")
    # A save pulled before data/.branch existed starts from data/.base, which held the same copy.
    [ -f "$BRANCH" ] || cat "$BASE" > "$BRANCH" 2>/dev/null || true
    # Each try starts from the branch as it is now and changes only this run's files, so a push racing
    # another run's push is rebuilt on top of it instead of replacing it.
    for wait in 2 4 8 16 0; do
      fetch || true
      run=$(spelled "$run") # Another thread may have saved a new game under this name in other capitals.
      if is_deleted "$run"; then
        echo "Not pushed: run $run was deleted. The save here is untouched. \`scripts/saves.sh restore --run $run\` brings the run back, and then a push goes through." >&2
        exit 1
      fi
      if moved "$run" "$sql_blob"; then
        echo "Not pushed: the saves branch holds newer turns of run $run than the ones this save was loaded from. Another thread has played it. The save here is untouched. \`scripts/saves.sh pull --run $run --discard\` loads the newer turns and keeps this save beside them as a .bak file." >&2
        exit 1
      fi
      parent=$(git rev-parse -q --verify refs/remotes/origin/saves || true)
      tree=$({
        edit "$sql_blob" "$(path_of "$run" sql)"
        [ -z "$url_blob" ] || edit "$url_blob" "$(path_of "$run" url)"
        [ -z "$story_blob" ] || edit "$story_blob" "$(path_of "$run" story.url)"
      } | new_tree "$parent")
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
  delete|restore)
    if [ "$step" = delete ] && [ "$loaded" = "$run" ]; then
      echo "Run $run is the one loaded here. Pull another run first, then delete it." >&2
      exit 1
    fi
    move_run "$run" "$step"
    [ -z "$loaded" ] || write_runs "$loaded" # With no run loaded, the next pull writes the list.
    ;;
  list)
    status=0
    fetch || status=$?
    [ "$status" = 3 ] && { echo "Could not reach the saves branch." >&2; exit 1; }
    [ "$status" = 1 ] && { echo "No saves yet."; exit 0; }
    grep -E '^(pantheon|runs/[A-Za-z0-9-]+)\.sql$' <<< "$FILES" | while read -r file; do
      name="${file%.sql}"
      name="${name#runs/}"
      [ "$name" = pantheon ] && name=main
      when=$(git log -1 --format=%cs refs/remotes/origin/saves -- "$file")
      page=$(show "$(path_of "$name" url)" 2>/dev/null || echo "no page yet")
      echo "$name  last saved $when  $page"
    done
    deleted_names | while read -r name; do echo "$name  deleted"; done
    ;;
esac
