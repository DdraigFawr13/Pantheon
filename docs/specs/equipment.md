# Equipment across campaigns

A dagger with a stamina rune can help a tired fighter keep attacking. A second dagger of the same kind can carry a different rune. Each copy keeps its own upgrades and spent charges through a switch, a save, a replay and a smith's improvement.

## At the table

Open **Character → Carried**. Read the selected copy and any spares. **Improve or enchant** shows the material, quantity on hand, price and resulting item before you confirm. Selecting a spare of the type already equipped switches copies. Selecting a copy in the pack leaves it in the pack until you equip it. These actions cost no story turn and are locked in battle. In a fight, **Prepare as my move** drafts a consumable action. Check the threat before submitting it. Drinking uses your exchange and enemies can hit you.

### Advancement

The item's tier starts at its catalogue tier (at least 1). Rarity describes the base item. Stars and tier describe further work.

| Work | Cost | Result |
| --- | --- | --- |
| Add a star | Current tier × next star in salvage | Up to five stars. A recovery rune gains one available charge. |
| Raise one tier | Current tier in stairglass | Requires three stars. Cannot exceed your tier or Tier 8. Keeps stars, rune and spent charges. |
| Fit or replace a rune | Current tier in stairglass | One rune per piece. Replacing it destroys the prior enchantment. The new rune starts full. |

For each tier raised above the catalogue tier, add 6 damage to a weapon, 2 block points to armour or +1 to the charm's named check. Each star adds the current tier in damage, 1 block point or +1 to the named check, respectively. A Tier 1 dagger with three stars deals 5 + 3 weapon damage. Raising it to Tier 2 makes that 5 + 6 + 6. The wielder's own damage is separate.

Armour takes its base protection first. Extra work can reduce the remainder to three points. If the remainder is already lower, it stays lower. Guard, wards and other defences still apply. A heavily upgraded shirt may help more against a heavy blow than against a light one.

### Enchantments

A stat rune adds +1 to rolls using Vigor, Agility, Intellect, Resolve or Presence, as chosen. This does not raise the underlying attribute or its resource maximum. A recovery rune restores up to tier + 2 mana or stamina when its condition occurs.

| Equipped slot | Recovery condition |
| --- | --- |
| Weapon | Land a weapon attack. Multiple hits from that attack cost one charge together. |
| Armour | Take damage in an exchange while benefiting from armour and remain standing. |
| Charm | Roll the charm's named check. A preview or automatic outcome spends nothing. |

Recovery uses one of 2 + stars charges only when it restores something. A full rest refills all copies. Previewing, switching and saving cannot refill them. A conjured weapon replaces the physical weapon's benefits while active. Mana Blade has a separate attack counter. Switching physical weapons removes the temporary edge.

### Campaign and save rules

- The shared catalogue defines base gear. In a rewards table, an item entry can also specify `stars`, `rune` and `scale_tier`. For example, `{item: sword, weight: 1, stars: 2, rune: stamina, scale_tier: true}` gives the new copy the character's tier up to 8, with a minimum of the base tier. Existing drop weights and random draws stay intact.
- Oath equipment and keepsakes keep their own rules. Narrative objects alone grant no mechanical bonuses. To award functional gear, use a real catalogue item and an engine award.
- Inventory counts remain authoritative. `finishes` stores only the per-copy work needed to reconstruct each stack. Index zero is selected. Plain trailing copies are implicit. Old saves start with no extra work. Sales remove a plain spare first, then the last spare before the selected copy. Prices, names and weapon history retain their existing catalogue rules.
- Use `Pantheon gear: tune dagger:0:star` through the Table or `/tune dagger:0:star` in the terminal. Other operations include `raise`, rune names and `select` on a spare. Use the latest workshop keys after every action. Material prices and eligibility are recomputed by the engine.

## Verification

Run from the repository root with the project environment active.

```sh
pytest tests/engine/test_equipment.py tests/engine/test_weapon_magic.py
pytest tests/test_session.py -k 'equipment or gear'
pytest tests/engine/test_gear_d230.py tests/engine/test_improve_gear_d238.py tests/test_pointers_d266.py tests/test_table_page.py
pytest -n auto --cov --cov-report= --cov-fail-under=90
pytest -n auto -m kit_fights
ruff check .
ruff format --check .
mypy
node .claude/master/sync.mjs --check
```

On a disposable campaign, grant two daggers, salvage and stairglass. At 375 px width, preview a stamina enchantment and check the price and charges without sending. Confirm once and verify a single receipt, unchanged story turn, changed screen version and persisted stats. Switch to the plain copy and back. Spend a charge while tired, reload, then rest fully. In a fight, confirm that equipment changes are unavailable. Prepare a tonic, check that nothing was sent, change the draft and try again. The edited draft must survive.

## Conjured weapon quality and Mana Blade

Choose Vigor to drive a blow home or Agility to place it precisely. Both skills use the physical technique even on their first attack. Preparing magic outside combat still uses the affinity stat.

A conjured weapon starts at +1 to hit and 6 damage. Mana Blade adds 3 damage per hit for the next two attacks after a successful activation. At 35 Intellect, each gains 1 damage. Each further 15 Intellect adds another 1, up to +8 each. Current Intellect determines quality. This bonus leaves accuracy and duration unchanged. A weapon with an edge already active benefits from both. Reapplying the edge refreshes its duration and never stacks a second edge.

Check with `pytest tests/engine/test_weapon_magic.py tests/test_skill_cards.py tests/test_clear_cards_d266.py tests/test_story_words_d236.py`. Change only Intellect and compare the modifier, damage preview and actual hit. A change to another affinity spell's roll is a regression.
