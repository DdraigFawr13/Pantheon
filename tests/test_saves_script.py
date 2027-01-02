"""scripts/saves.sh keeps each named run's save as its own file on the `saves` branch (D-041, D-149).

The script runs in a throwaway clone of a throwaway remote. A fake `uv` stands in for `pantheon session
export|import`: export copies data/pantheon.db to the dump, import copies the dump back.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# Windows can't run a .sh file by itself, and its process search finds System32's WSL bash before PATH,
# so the script runs under the bash that PATH names first (Git Bash on the Windows runner).
BASH = shutil.which("bash") or "bash"

FAKE_UV = """#!/usr/bin/env bash
# uv run -q pantheon session export|import FILE
set -e
step="$5"; file="$6"
case "$step" in
  export) cp data/pantheon.db "$file" ;;
  import) [ -f data/pantheon.db ] && mv data/pantheon.db data/pantheon.db.bak; cp "$file" data/pantheon.db ;;
  ended) (cd "$file"; for f in *.sql; do [ ! -e "$f" ] || echo "$f=$(cat "$f")"; done) > data/past.json ;;
  *) exit 9 ;;
esac
"""


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


class Clone:
    def __init__(self, path: Path, env: dict[str, str]) -> None:
        self.path = path
        self.env = env

    def run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [BASH, "scripts/saves.sh", *args],
            cwd=self.path,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def save(self, text: str) -> None:
        (self.path / "data").mkdir(exist_ok=True)
        (self.path / "data" / "pantheon.db").write_text(text)

    def local(self) -> str:
        return (self.path / "data" / "pantheon.db").read_text()


@pytest.fixture
def setup(tmp_path: Path):  # type: ignore[no-untyped-def]
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text(FAKE_UV)
    uv.chmod(uv.stat().st_mode | stat.S_IEXEC)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }

    def clone(name: str) -> Clone:
        path = tmp_path / name
        (path / "scripts").mkdir(parents=True)
        shutil.copy(ROOT / "scripts" / "saves.sh", path / "scripts" / "saves.sh")
        git(path, "init", "-q")
        git(path, "remote", "add", "origin", str(remote))
        return Clone(path, env)

    def remote_file(name: str) -> str | None:
        found = subprocess.run(["git", "show", f"saves:{name}"], cwd=remote, capture_output=True, text=True)
        return found.stdout if found.returncode == 0 else None

    return clone, remote_file


def test_d149_runs_keep_separate_files_and_main_stays_pantheon_sql(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    a.save("ddraig")
    assert a.run("push").returncode == 0
    b.save("tier2")
    assert b.run("push", "--run", "tier2").returncode == 0
    assert remote_file("pantheon.sql") == "ddraig"
    assert remote_file("runs/tier2.sql") == "tier2"


def test_d149_pushes_from_two_clones_keep_both_runs(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    a.save("first")
    assert a.run("push", "--run", "one").returncode == 0
    b.save("second")
    assert b.run("push", "--run", "two").returncode == 0
    a.save("first, later")
    assert a.run("push").returncode == 0
    assert remote_file("runs/one.sql") == "first, later"
    assert remote_file("runs/two.sql") == "second"
    assert remote_file("pantheon.sql") is None


def test_d149_pull_loads_the_named_run_and_push_remembers_it(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b, c = clone("a"), clone("b"), clone("c")
    a.save("ddraig")
    assert a.run("push").returncode == 0
    c.save("tier2")
    assert c.run("push", "--run", "tier2").returncode == 0
    done = b.run("pull", "--run", "tier2")
    assert done.returncode == 0, done.stderr
    assert b.local() == "tier2"
    b.save("tier2, turn 5")
    assert b.run("push").returncode == 0
    assert remote_file("runs/tier2.sql") == "tier2, turn 5"
    assert remote_file("pantheon.sql") == "ddraig"


def test_d149_a_new_run_sets_the_old_local_save_aside(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a = clone("a")
    a.save("ddraig")
    a.run("push")
    done = a.run("pull", "--run", "fresh")
    assert done.returncode == 0, done.stderr
    assert "new game" in done.stdout
    assert not (a.path / "data" / "pantheon.db").exists()
    assert any(p.name.startswith("pantheon.db.") for p in (a.path / "data").iterdir())  # Kept, never deleted.
    a.save("fresh game")
    assert a.run("push").returncode == 0
    assert remote_file("runs/fresh.sql") == "fresh game"
    assert remote_file("pantheon.sql") == "ddraig"


def test_d149_push_refuses_a_run_other_than_the_one_loaded(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a = clone("a")
    a.save("tier2")
    a.run("push", "--run", "tier2")
    a.save("tier2 again")
    done = a.run("push", "--run", "other")
    assert done.returncode != 0
    assert remote_file("runs/other.sql") is None


@pytest.mark.parametrize("name", ["../x", "-A", "a b", "a/b", "", "x" * 33])
def test_d149_bad_run_names_are_refused(setup, name: str) -> None:  # type: ignore[no-untyped-def]
    clone, _ = setup
    a = clone("a")
    a.save("x")
    assert a.run("push", "--run", name).returncode == 2


def test_d149_the_page_link_travels_with_the_run_and_list_shows_it(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    a.save("tier2")
    (a.path / "data" / "page.url").write_text("https://claude.ai/artifact/abc\n")
    assert a.run("push", "--run", "tier2").returncode == 0
    assert remote_file("runs/tier2.url") == "https://claude.ai/artifact/abc\n"
    assert b.run("pull", "--run", "tier2").returncode == 0
    assert (b.path / "data" / "page.url").read_text() == "https://claude.ai/artifact/abc\n"
    listed = b.run("list")
    assert listed.returncode == 0
    assert "tier2" in listed.stdout and "https://claude.ai/artifact/abc" in listed.stdout


def test_d309_each_run_keeps_the_link_of_its_own_story(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    a.save("first")
    assert a.run("push", "--run", "main").returncode == 0
    a.save("tier2")
    (a.path / "data" / ".run").unlink()
    (a.path / "data" / ".branch").unlink()
    (a.path / "data" / "story.url").write_text("https://claude.ai/artifact/abc\n")
    assert a.run("push", "--run", "tier2").returncode == 0
    assert remote_file("runs/tier2.story.url") == "https://claude.ai/artifact/abc\n"
    story = b.path / "data" / "story.url"
    assert b.run("pull", "--run", "tier2").returncode == 0
    assert story.read_text() == "https://claude.ai/artifact/abc\n"
    assert b.run("pull", "--run", "main").returncode == 0  # Its page is older than the links kept here.
    assert story.read_text() == "https://claude.ai/artifact/38YWQkoJp5EMmx7UDXVU2W\n"
    assert b.run("delete", "--run", "tier2").returncode == 0
    assert remote_file("runs/tier2.story.url") is None and remote_file("deleted/tier2.story.url")
    assert b.run("restore", "--run", "tier2").returncode == 0
    assert remote_file("runs/tier2.story.url") == "https://claude.ai/artifact/abc\n"
    assert b.run("pull", "--run", "brand-new").returncode == 0
    assert not story.exists()  # A new game has no story page, and never another run's.


def test_m5_s1_pull_lists_every_run_for_the_table_page(setup) -> None:  # type: ignore[no-untyped-def]
    import json

    clone, _ = setup
    a, b = clone("a"), clone("b")
    for run, text in (("main", "ddraig"), ("zeta", "z"), ("ashes", "a")):
        assert a.run("pull", "--run", run).returncode == 0
        a.save(text)
        assert a.run("push", "--run", run).returncode == 0
    assert b.run("pull", "--run", "ashes").returncode == 0
    runs = json.loads((b.path / "data" / "runs.json").read_text())
    assert runs == {"current": "ashes", "runs": ["main", "ashes", "zeta"], "deleted": []}
    # A run with no save yet is listed too, so the page can show the new run at once.
    assert b.run("pull", "--run", "new-1").returncode == 0
    runs = json.loads((b.path / "data" / "runs.json").read_text())
    assert runs == {"current": "new-1", "runs": ["main", "ashes", "new-1", "zeta"], "deleted": []}


def test_m5_s1_the_first_pull_with_no_saves_branch_lists_one_run(setup) -> None:  # type: ignore[no-untyped-def]
    import json

    clone, _ = setup
    a = clone("a")
    assert a.run("pull").returncode == 0
    assert json.loads((a.path / "data" / "runs.json").read_text()) == {
        "current": "main",
        "runs": ["main"],
        "deleted": [],
    }


@pytest.mark.parametrize("name", ["runs", "screen", "Runs", "SCREEN"])
def test_m5_s1_the_table_pages_doc_names_are_not_run_names(setup, name: str) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a = clone("a")
    a.save("x")
    assert a.run("pull", "--run", name).returncode == 2
    assert a.run("push", "--run", name).returncode == 2
    assert remote_file(f"runs/{name}.sql") is None


def test_d158_pull_never_drops_turns_that_were_not_pushed(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a = clone("a")
    a.save("turn 1")
    assert a.run("push").returncode == 0
    a.save("turn 2")
    for args in (("pull",), ("pull", "--run", "other")):
        refused = a.run(*args)
        assert refused.returncode == 1 and "never pushed" in refused.stderr
        assert a.local() == "turn 2"
    assert a.run("push").returncode == 0
    assert a.run("pull").returncode == 0 and a.local() == "turn 2"  # Pushed, so nothing is lost.
    a.save("turn 3")
    assert a.run("pull", "--run", "main", "--discard").returncode == 0
    assert a.local() == "turn 2" == remote_file("pantheon.sql")


def test_d159_push_refuses_when_another_thread_has_pushed_newer_turns(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    a.save("turn 1")
    assert a.run("push").returncode == 0
    assert b.run("pull").returncode == 0
    b.save("turn 2 by b")
    assert b.run("push").returncode == 0
    a.save("turn 2 by a")
    refused = a.run("push")
    assert refused.returncode == 1 and "newer turns" in refused.stderr
    assert remote_file("pantheon.sql") == "turn 2 by b" and a.local() == "turn 2 by a"
    assert a.run("push").returncode == 1  # Asking again does not get it through.
    # The way out the message names: load the newer turns, with this save kept beside them.
    assert a.run("pull", "--run", "main", "--discard").returncode == 0
    assert a.local() == "turn 2 by b"
    assert (a.path / "data" / "pantheon.db.bak").read_text() == "turn 2 by a"
    a.save("turn 3 by a")
    assert a.run("push").returncode == 0 and remote_file("pantheon.sql") == "turn 3 by a"


def test_d159_a_new_run_two_threads_start_is_not_overwritten(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    for c in (a, b):
        assert c.run("pull", "--run", "new").returncode == 0  # No save on the branch yet.
    a.save("a's game")
    assert a.run("push").returncode == 0
    b.save("b's game")
    assert b.run("push").returncode == 1
    assert remote_file("runs/new.sql") == "a's game"


def test_d159_another_runs_push_or_a_lost_reply_does_not_block_a_push(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    a.save("turn 1")
    assert a.run("push").returncode == 0
    b.save("other")
    assert b.run("push", "--run", "other").returncode == 0  # The branch moved, but not this run.
    # The branch took turn 2, but the container never heard back.
    before = (a.path / "data" / ".branch").read_text()
    a.save("turn 2")
    assert a.run("push").returncode == 0
    taken = (a.path / "data" / ".branch").read_text()
    (a.path / "data" / ".branch").write_text(before + taken)
    a.save("turn 3")
    assert a.run("push").returncode == 0
    assert remote_file("pantheon.sql") == "turn 3"


def test_d159_a_save_pulled_before_the_check_existed_can_still_push(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a = clone("a")
    a.save("turn 1")
    assert a.run("push").returncode == 0
    (a.path / "data" / ".branch").unlink()  # The old script kept only data/.base.
    a.save("turn 2")
    assert a.run("push").returncode == 0
    assert remote_file("pantheon.sql") == "turn 2"


def test_d179_only_a_new_run_lists_the_others_and_every_pull_drops_the_old_list(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    a.save("character_created:ddraig")
    a.run("push")
    b.save("sarina")
    b.run("push", "--run", "ashes")
    past = a.path / "data" / "past.json"
    done = a.run("pull", "--run", "fresh")
    assert done.returncode == 0, done.stderr
    assert past.read_text().split() == ["ashes.sql=sarina", "main.sql=character_created:ddraig"]
    assert (remote_file("pantheon.sql"), remote_file("runs/ashes.sql")) == (
        "character_created:ddraig",
        "sarina",
    )
    a.save("nobody made yet")
    a.run("push", "--run", "fresh")
    assert (
        a.run("pull", "--run", "fresh").returncode == 0
    )  # Pushed before a character was made: still offered.
    assert past.read_text().split() == ["ashes.sql=sarina", "main.sql=character_created:ddraig"]
    assert a.run("pull", "--run", "main").returncode == 0
    assert not past.exists()


def test_d261_a_pull_lists_the_talents_of_every_run_and_of_deleted_ones(setup) -> None:  # type: ignore[no-untyped-def]
    clone, _ = setup
    a = clone("a")
    row = 'INSERT INTO "events" VALUES(\'t1\',2,\'talent_chosen\',\'{{"talent": "{}", "name": "x"}}\');'
    offer = "VALUES('t1',1,'talent_offered','{\"options\": [\"unique_grave_bond_life1\"]}');"
    for run, talent in (
        ("one", "unique_kind_seed_flame1"),
        ("two", "unique_late_roots_tide2"),
        ("main", "salt_luck"),
    ):
        a.run("pull", "--run", run)
        a.save(f"{offer}\n{row.format(talent)}\n")
        assert a.run("push", "--run", run).returncode == 0
    assert a.run("delete", "--run", "one").returncode == 0
    assert a.run("pull", "--run", "fresh").returncode == 0
    had = a.path / "data" / "had-talents.txt"
    assert had.read_text().split() == ["salt_luck", "unique_kind_seed_flame1", "unique_late_roots_tide2"]


def two_runs(clone, first: str = "main"):  # type: ignore[no-untyped-def]
    """A clone with `first` pushed and `ashes` loaded."""
    a = clone("a")
    a.save("ddraig")
    (a.path / "data" / "page.url").write_text("https://claude.ai/artifact/abc\n")
    assert a.run("push", "--run", first).returncode == 0
    assert a.run("pull", "--run", "ashes").returncode == 0
    a.save("sarina")
    assert a.run("push").returncode == 0
    return a


@pytest.mark.parametrize("name", ["main", "fresh"])
def test_d192_a_deleted_run_leaves_the_list_and_comes_back_as_it_was(setup, name: str) -> None:  # type: ignore[no-untyped-def]
    import json

    clone, remote_file = setup
    a = two_runs(clone, name)
    live = {ext: "pantheon." + ext if name == "main" else f"runs/{name}.{ext}" for ext in ("sql", "url")}
    runs = a.path / "data" / "runs.json"
    done = a.run("delete", "--run", name)
    assert done.returncode == 0, done.stderr
    assert [remote_file(live["sql"]), remote_file(live["url"])] == [None, None]
    assert remote_file("runs/ashes.sql") == "sarina" == a.local()  # The run being played is untouched.
    assert json.loads(runs.read_text()) == {"current": "ashes", "runs": ["ashes"], "deleted": [name]}
    assert f"{name}  deleted" in a.run("list").stdout
    assert a.run("delete", "--run", name).returncode == 0  # Asked twice, still deleted.
    assert a.run("restore", "--run", name).returncode == 0
    assert remote_file(live["sql"]) == "ddraig"
    assert remote_file(live["url"]) == "https://claude.ai/artifact/abc\n"
    assert remote_file(f"deleted/{name}.sql") is None
    assert json.loads(runs.read_text())["deleted"] == []
    assert a.run("pull", "--run", name).returncode == 0 and a.local() == "ddraig"


def test_d192_the_loaded_run_and_a_run_with_no_save_are_not_deleted(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a = two_runs(clone)
    refused = a.run("delete", "--run", "ashes")
    assert refused.returncode == 1 and "loaded here" in refused.stderr
    assert remote_file("runs/ashes.sql") == "sarina"
    for step in ("delete", "restore"):
        nobody = a.run(step, "--run", "nobody")
        assert nobody.returncode == 1 and "no save" in nobody.stderr
        assert a.run(step).returncode == 2  # Always named, never a default.
        assert a.run(step, "--run", "../x").returncode == 2


def test_d192_a_thread_with_a_deleted_run_open_cannot_save_it_back(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a = two_runs(clone)
    b = clone("b")
    assert b.run("pull", "--run", "main").returncode == 0
    assert a.run("delete", "--run", "main").returncode == 0
    b.save("ddraig, turn 2")
    refused = b.run("push")
    assert refused.returncode == 1 and "was deleted" in refused.stderr
    assert remote_file("pantheon.sql") is None and b.local() == "ddraig, turn 2"
    assert a.run("restore", "--run", "main").returncode == 0
    assert b.run("push").returncode == 0 and remote_file("pantheon.sql") == "ddraig, turn 2"


def test_d229_a_push_that_is_tried_again_reads_the_branch_again(setup, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """The branch's files are listed once a try: a run deleted between two tries is seen by the second."""
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    for one, name in ((a, "ashes"), (b, "main")):
        one.run("pull", "--run", name)
        one.save(f"{name}-1")
        assert one.run("push").returncode == 0
    a.save("ashes-2")
    waits = tmp_path / "bin" / "sleep"
    waits.write_text("#!/usr/bin/env bash\n")  # The wait before the second try.
    waits.chmod(0o755)
    hook = a.path / ".git" / "hooks" / "pre-push"  # Runs as the first try leaves, and stops it.
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(
        f"#!/usr/bin/env bash\nrm \"$0\"\nunset GIT_DIR\ncd '{b.path.as_posix()}'\n"
        "bash scripts/saves.sh delete --run ashes >&2\nexit 1\n"
    )
    hook.chmod(0o755)
    refused = a.run("push")
    assert refused.returncode == 1 and "run ashes was deleted" in refused.stderr, refused
    assert remote_file("deleted/ashes.sql") == "ashes-1" and remote_file("runs/ashes.sql") is None


def test_d192_a_deleted_name_stays_taken_and_its_characters_leave_with_it(setup) -> None:  # type: ignore[no-untyped-def]
    clone, _ = setup
    a = two_runs(clone)
    assert a.run("delete", "--run", "main").returncode == 0
    refused = a.run("pull", "--run", "main")
    assert refused.returncode == 1 and "was deleted" in refused.stderr
    assert a.local() == "sarina"  # Nothing here moved.
    assert a.run("pull", "--run", "new").returncode == 0
    assert (a.path / "data" / "past.json").read_text().split() == ["ashes.sql=sarina"]  # D-179.


def test_d205_a_run_keeps_its_capitals_wherever_its_name_is_used(setup) -> None:  # type: ignore[no-untyped-def]
    import json

    clone, remote_file = setup
    a = two_runs(clone, "Ashen-Crown")
    runs = a.path / "data" / "runs.json"
    assert remote_file("runs/Ashen-Crown.sql") == "ddraig"
    assert json.loads(runs.read_text())["runs"] == ["Ashen-Crown", "ashes"]
    assert "Ashen-Crown  last saved" in a.run("list").stdout
    assert a.run("delete", "--run", "Ashen-Crown").returncode == 0
    assert json.loads(runs.read_text())["deleted"] == ["Ashen-Crown"]
    assert "Ashen-Crown  deleted" in a.run("list").stdout
    assert a.run("restore", "--run", "Ashen-Crown").returncode == 0
    assert a.run("pull", "--run", "Ashen-Crown").returncode == 0 and a.local() == "ddraig"
    assert json.loads(runs.read_text())["current"] == "Ashen-Crown"


def test_d205_names_that_differ_only_in_capitals_are_one_run(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a = two_runs(clone)  # `ashes` is loaded and `main` is not.
    assert a.run("push", "--run", "ASHES").returncode == 0
    refused = a.run("delete", "--run", "Ashes")
    assert refused.returncode == 1 and "loaded here" in refused.stderr
    assert a.run("pull", "--run", "Main").returncode == 0 and a.local() == "ddraig"
    assert a.run("delete", "--run", "Ashes").returncode == 0
    assert remote_file("deleted/ashes.sql") == "sarina"
    refused = a.run("pull", "--run", "Ashes")
    assert refused.returncode == 1 and "Run ashes was deleted" in refused.stderr
    assert a.run("restore", "--run", "ASHES").returncode == 0
    assert a.run("pull", "--run", "Ashes").returncode == 0 and a.local() == "sarina"
    assert (a.path / "data" / ".run").read_text() == "ashes\n"
    for spelling in ("Ashes", "ASHES"):
        assert remote_file(f"runs/{spelling}.sql") is None and remote_file(f"deleted/{spelling}.sql") is None


def test_d205_two_new_games_named_alike_at_once_keep_the_first(setup) -> None:  # type: ignore[no-untyped-def]
    clone, remote_file = setup
    a, b = clone("a"), clone("b")
    for one, name in ((a, "Ember"), (b, "ember")):
        assert one.run("pull", "--run", name).returncode == 0  # Neither name is on the branch yet.
        one.save(name)
    assert a.run("push").returncode == 0
    refused = b.run("push")
    assert refused.returncode == 1 and "Another thread has played it" in refused.stderr
    assert remote_file("runs/Ember.sql") == "Ember" and remote_file("runs/ember.sql") is None
    assert b.local() == "ember"


def test_d205_the_page_the_script_and_the_guard_take_the_same_names() -> None:
    for path in ("docs/play/pantheon-table.html", "scripts/saves.sh", ".claude/hooks/play-guard.mjs"):
        assert "^[A-Za-z0-9][A-Za-z0-9-]{0,31}$" in (ROOT / path).read_text(encoding="utf-8"), path
