# Five ways to play between fights

[Feature audit and proposed fixes](../audit/2026-12-27-design.md) · 27 December 2026 · [Tested revision](https://github.com/DdraigFawr13/Pantheon/tree/3bd0561e59bd371f49234e00eb62a357d6bc75a1)

## What was played

These are five scripted player goals. Two independent reviewers read the relevant systems. The lead ran the scenarios. No human feedback or blind tester dialogue is implied.

The repository has a play workflow and a separate narrator evaluation. The planned standard playtest document is still pending under D-243. I adapted the play workflow to local temporary databases, using the repository’s Game helper for create, choose, begin, narrate, tool, commit, screen and home. Other probes use engine fixtures to reach rare states directly. No live page, owner save, narrator grading or private story is involved. The questions below follow D-243. Only the owner can judge fun.

## Findings from the table and engine

### 1. A friend who keeps the same promise every week

**Goal.** Earn someone's trust through ordinary reliability. Neutral at the start. Two distinct loans on different days, same person and outcome. Only the second promise changes from “bring back the rope” to “return the rope” in the control.

| Two loans | Same wording | Rephrased second promise |
| --- | --- | --- |
| Kept both | Neutral, one deed | Friendly, two deeds |
| Broke both | Neutral, one deed | Wary, two deeds |
| Missed both deadlines | Neutral, one deed | Wary, two deeds |

All six histories replayed. Replaying correctly preserves the wrong result. Keep the existing trust words and daily cap. The strongest player feedback would be seeing the second kept promise in People and the next request reflecting the new relationship.

### 2. A survivor dealing with a loss

**Goal.** Find out whether anyone else still comes by after a friendship ends badly. A trusted visitor joined during their open visit. Another friend received help. Fleeing a fight left the visitor behind. In one run the player stopped searching, in the other the deadline elapsed.

| Check after eight days | Gave up | Expired |
| --- | --- | --- |
| Companion gone | Yes | Yes |
| Original visit still open | Yes | Yes |
| New visitor eligible | No | No |
| After resolving only the old visit | Ode | Ode |

The control establishes eligibility, not a guarantee that the narrator will stage an encounter immediately. Preserve the loss. Let other relationships continue without requiring a player to finish a visit with someone gone for good.

### 3. A leatherworker who plans purchases

**Goal.** Decide whether to buy a weapon while crafting armour. Follow the existing profession walk, setting each level and taking the available improvement immediately. Craft outcomes were forced to triumph. The level advances are fixtures, not earned campaign progress.

| When inspected | Actual grants so far | What the level road implied |
| --- | --- | --- |
| 4 | Armour improved at 2 and 4 | Both parts shown. No later weapon indicated |
| 7 | A sword added | Parts at 3, 5 and 7 |
| 10 | A keen sword added | Parts at 2, 4, 6, 8 and 10 |

Keep the mixed reward progression. Split the road into confirmed receipts and conditional opportunities. A useful line after Level 7 would be “Found a sword. Your next armour improvement needs a higher tier.” Show that only when the engine can establish both facts.

### 4. A smith with almost no money left

**Goal.** Train and work in the same week without losing the last coin by surprise. Both menus said “Dagger (1 sp for materials)” and described two tries. Both checks were forced to succeed where funds allowed.

| Available after bed | Made | Materials paid | Left |
| --- | ---: | ---: | ---: |
| 199 cp | 1 | 100 cp | 99 cp |
| 200 cp | 2 | 200 cp | 0 cp |

The one-copper difference changes what the player commits to. Keep the automatic purchase and show the ceiling beside the action. A follow-up should include one attempt's ore already in the pack, where the first attempt can cost nothing and the second still require coin.

### 5. A settler saving for a workshop

**Goal.** Decide if owning a workshop is worth saving for before spending anything. In the seed 42 session the starting purse held 12 sp. The Table showed a 2 gp place and the correct 188 sp shortfall. Adding 270 sp via a test fixture enabled purchase. The 70 sp workshop appeared after buying. Building it left 12 sp. The workshop described its crafting and gathering benefit.

I loaded seven engine screens in the Table script with jsdom and a local stand-in for the artifact service. The short and in-combat buy buttons sent nothing. The funded buy and the first build sent the correct home commands. The session executed the equivalent commands separately. This checks message construction without claiming live delivery or visual layout.

The repository economy simulation gave the following results for jobs every 20 turns and small rifts every 60, with 100 runs per schedule. The savings share applies to earnings plus the full starting purse. The simulator buys cheapest rooms first. Percentages refer to reaching the cost before Tier 1 ends.

| Schedule | Home at 50% saved | Home at 100% saved | First room at 100% saved |
| --- | ---: | ---: | ---: |
| Default | 4% | 99% | 62% |
| Week interval set to 6 | 3% | 97% | 51% |

The second schedule is a sensitivity check. The simulation assumes a pattern of play, abstracts job effort and does not measure real demand. Preserve D-176 pricing. Let a player see the place, workshop and combined cost first.

## D-243 debrief

| Perspective | Did growth register? | What confused the decision? | Reason to return, as a hypothesis |
| --- | --- | --- | --- |
| Reliable friend | Only the reworded control reached Friendly | Repetition erased credit | See a friend respond differently |
| Survivor | No progression measured | Nobody else could visit | Discover who still comes looking |
| Leatherworker | Yes in equipment | The road changed the past | Finish the next piece |
| Smith | Output doubled at the boundary | Two attempts shared one visible price | Plan one more profitable week |
| Settler | Yes once a room existed | Benefits arrived after spending | Work toward a chosen room |

**Were fights too easy?** Unscored for all five. The session control played the opening, aftermath, encounter and one attack through commit. Exchange 1 became exchange 2. The Table printed the roll, modifier, sum and target. The companion scenario forced a successful retreat. Neither is a balance sample. The scripted saves cannot establish willingness to return.

## What I would build next

**First prototype — one personal goal.** Let the player pin an existing room or improvement. Under Character, show the target, what is already held, what remains and one known way to progress. Use existing engine facts only. No extra quest currency, passive income, unearned hints or permanent banner. Once built, replace the target with the benefit. Test whether a returning player can identify their next useful action without opening a reference page.

**Second prototype — the last thing that mattered.** Give each person one recent consequence in People, tied to the recorded event. For a promise, show the commitment and how it ended. For a loss, distinguish a closed visit from a debt that survives. Keep trust numeric values private. Test by asking a fresh player why the relationship changed and what they can still do.

**Third prototype — a craft plan for the week.** Compare the selected recipe with the player's stock, maximum automatic purchase and resulting purse range. Reuse the engine calculation for the week and the recipe card. Test whether players can predict the 199/200 cp outcomes before sending. Add no new confirmation unless testing shows people still overspend.

## Fresh-player briefs for a follow-up

Give each tester only one line. Keep the audit and expected results away from them. Ask the same four questions after a sitting. Record chosen actions, any abandoned goal and the first screen that changed the player's plan.

1. Make a friend by doing a small favour regularly.
2. After a bad retreat, decide when to stop looking and reconnect with someone else.
3. Make your own armour and decide when a weapon is worth paying for.
4. Finish a week of work with enough left for tomorrow.
5. Decide whether to settle in this town and what to save for first.

## Reproduction

Use the pinned main revision above. Save the Python block below as `/tmp/probe.py` outside the checkout. It prints observations and asserts replay for the promise cases. A passing probe means it ran, not that the findings have been fixed.

```sh
uv run python -m pytest -p tests.conftest -s -q /tmp/probe.py
uv run python scripts/jobs_sim.py --runs 100 --seed 42
uv run python scripts/jobs_sim.py --runs 100 --seed 42 --week-every 6
uv run pytest -n 4 tests/engine/test_trust.py tests/engine/test_companion.py tests/engine/test_craft_in_town_d238.py tests/engine/test_improve_gear_d238.py tests/engine/test_weeks.py tests/test_home_commands.py tests/test_table_page.py
```

For the Table control, use the helpers in tests/test_session.py. Save screens after Game.aftermath, after _start_a_fight on a fresh game, and after the first attack as in test_session_fight_option_rolls_the_exchange_before_prose_D_039. On another fresh Game.started, capture before and after tests.test_home_commands.pay(game.db, 27000), then after home buy and home build workshop. Supply each as game/screen with no run list. Open Character and tap the first home action. Inspect the outgoing message locally.

```python
from tests.engine.test_magic import force  # noqa: F401
from tests.engine import test_trust as t, test_companion as c
from tests.engine import test_improve_gear_d238 as g, test_craft_in_town_d238 as w
from pantheon.ui.cli.level_page import road
from pantheon.engine import trust


def test_audit(force):
    for change in [False, True]:
        for kept in [False, True, None]:
            s = t.meet()
            for i in range(2):
                data = dict(t.PROMISE, description=f"Loan {'two' if i else 'one'}")
                if i and change:
                    data["promise"] = "return the rope"
                if kept is None:
                    t.call(s, "register_hook", **data, days=2)
                    s = t.next_day(s, 3)
                else:
                    h = t.call(s, "register_hook", **data)["hook_id"]
                    s = t.turn(s)
                    t.call(s, "resolve_hook", hook_id=h, reason="due", kept=kept)
                s = t.next_day(s)
            print("changed", change, "kept", kept, t.who(s).trust, len(t.who(s).deeds))
            t.assert_replays(s)
    for timeout in [True, False]:
        s = c.someone("trusted")
        t.deed(s, "help", "You hauled the load for them")
        s = t.next_day(s)
        h = t.call(s, "register_hook", **t.VISIT)["hook_id"]
        s = t.turn(s)
        t.call(s, "offer_companion", npc="Tam", style="blade", **c.VALUES)
        c.companion.answer(s, yes=True)
        s = t.turn(s)
        t.call(s, "introduce_npc", name="Ode", role="porter", tier=1, disposition="friendly")
        t.deed(s, "help", "You carried her bags", name="Ode")
        s = t.turn(s)
        t.call(s, "start_fight", foes=[c.WOLF, c.WOLF], reason="they come")
        c.fell(s)
        c.resolve_exchange(s, "flee", None, c.Outcome.SUCCESS)
        s = t.turn(s)
        if not timeout:
            c.companion.part(s)
        s = t.next_day(s, 8)
        c.companion.settle(s)
        print(
            "timeout",
            timeout,
            "gone",
            t.who(s).gone,
            "visits",
            [(x.id, x.resolved) for x in s.state.hooks if x.visit],
            trust.visitor(s.state),
        )
        if any(x.visit and not x.resolved for x in s.state.hooks):
            t.call(s, "resolve_hook", hook_id=h, reason="closed")
            print("after closing", trust.visitor(s.state)[0].name)
    force(w.Outcome.SUCCESS)
    for funds in [199, 200]:
        s = w.ready(profession="smith", purse=w.BED + funds)
        print(w.pick(s, "trade")["targets"][0], w.pick(s, "trade")["gives"])
        train = w.pick(s, "train")["targets"][0]["id"]
        w.weeks.spend(s, f"trade dagger; train {train}")
        print(funds, s.state.purse_cp, len(w.of(s.events, "crafted")))
    force(g.Outcome.TRIUMPH)
    s = g.at("leatherworker", 1, purse=100000)
    for n in range(1, 11):
        s = g.turn(s)
        s.state.level = n
        g.gear.find(s, "x")
        if g.parts(s):
            g.improves(s, "improve_armour")
        if n in (1, 4, 7, 10):
            print(n, g.found(s), road(s.state, g.DATA))
```
