# Handoff archive, November 2026

- 2026-11-03 Master upgrade to v4.4.0 (D-040), PR #17 merged.
- 2026-11-06 Design form, superseded final check (moved from HANDOFF): https://claude.ai/artifact/YQjWtqPffUopaDLGUJ7Ysg
- 2026-11-06 Master upgrade to v4.11.0 (D-043) and the repo and tests audits, PR #20 merged; audit fixes, PR #21 merged (moved from HANDOFF).

- 2026-11-06 D-042: 25 base classes with traits and blurbs (`world/data/classes.yaml`, power_tiers.md table, gods' favoured classes); `class-design` skill; roster page https://claude.ai/artifact/96Gk7pos2FRTar4ezcyRfS.
- 2026-11-06 First session play, five turns: `docs/playtests/2026-11-06-session-play.md`. The owner: "the game works and the fundamentals are fun", the writing needs work and maybe shortening to move quicker ("we can get to that later"). Ddraig Fawr (he/him), Elementalist attuned to Storm, Enchanter, sworn to Ysmere; timeline `ddb27b36` on the `saves` branch.
- 2026-11-06 M1d on PR #19: #16 merged in (its tests moved from the cut Wager-bound to Warden). Nine solo fight traits (D-045) as data in `world/data/combat.yaml` `traits`, read by `engine/traits.py`, through `CheckRequest.bonus`; `choose attunement <element>`. Session play runs fights (a picked fight option rolls first, a Downed turn runs by itself, `session tool --file`). LitRPG direction (D-046).
- 2026-11-06 M1e on PR #19 (D-047, the owner's numbers, XP 15 % above the first draft): tier-scaled XP, foe XP and body loot, `grant_loot`, `adjust_inventory`, `adjust_currency`, five canon items, gear and tonics, `session use/equip/unequip`. `scripts/pacing_sim.py` estimates 7.0 h to Tier 2, so D-014 says about 7. M1f: `pantheon roll`, `sheet`, `log`. Game page: fight panel, Gear tab, Codex tab with sub-tabs and search. Scripted check: `docs/playtests/2026-11-06-m1-fight-check.md`.
