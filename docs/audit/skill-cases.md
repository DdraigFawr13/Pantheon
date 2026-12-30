# Skill follow-up sample

The ordinary fights and the prepared scenarios are counted separately. An accepted attempt may still fail its roll. A comparison labelled “never changed anything” means the sampled events matched after one effect row was removed. See the [targeted review](chatgpt-tabletop-review.md) for the independent checks.

## Repeat the sample

```sh
.venv/bin/python scripts/skill_lab.py --quick --jobs 1 \
    mending_tide glare slip_the_knot rooted pinned_in_light \
    wall_of_noon flurry running_wolf side_by_side x_arcanist_counterspell \
    x_inquisitor_mark_of_judgement y_pebble_shot y_stop_bleeding t2_elementalist_wellspring t2_inquisitor_accusation \
    thunderclap_kick locked_joints thin cold_hand finders_keepers \
    clean_hands take_their_pain push_away hold_firm shadow_ambush \
    ice_lens sworn_truth everywhere_at_once mana_step mana_to_health \
    charged_blade two_spells_at_once acid hide_among_doubles conjure_weapon \
    spare_heart borrow_a_turn teach_a_spell night_hunter take_its_shape \
    end_all_curses call_them_back set_a_task read_the_air
```

## Skill lab

44 skills, rules 2026.12.243: 7 a shared effect, alone in its form, 37 a rule of its own

| Skill | Best, close, worse | Best when | Wins, 1 elite | Wins, 2 elites | Adds | Look at |
|---|---|---|---|---|---|---|
| Mending Water | 60 uses | | | | | - |
| Glare | 60 uses | | | | | effect `own_mf7_glare` never changed anything |
| Loosen and Tie | 14 uses | | | | | - |
| Anchored | 60 uses | | | | | effect `own_mf7_rooted` never changed anything |
| Pinned in Light | 60 uses | | | | | - |
| High Noon | 60 uses | | | | | - |
| Flurry | 60 uses | | | | | effect `own_mf7_flurry` never changed anything |
| Running Wolf | 60 uses | | | | | effect `own_running_wolf` never changed anything |
| Side by Side | 60 uses | | | | | - |
| Counterspell | 0 uses | | | | | used 0 times, too few to judge: Foe N has no affinity, so there is no magic to undo |
| Mark of Judgement | 60 uses | | | | | - |
| Pebble Shot | 60 uses | | | | | effect `own_mf7_y_pebble_shot` never changed anything |
| Stop Bleeding | 60 uses | | | | | - |
| Wellspring | 60 uses | | | | | - |
| Accusation | 60 uses | | | | | effect `own_mf7_t2_inquisitor_accusation` never changed anything |
| Thunderclap Kick | 60 uses | | | | | effect `own_mf7_thunderclap_run` never changed anything |
| Freeze Solid | 60 uses | | | | | effect `frost_freeze` never changed anything |
| Ghost Form | 60 uses | | | | | - |
| Ghost Hand | 60 uses | | | | | effect `own_mf7_cold_hand` never changed anything |
| Scrap Strike | 60 uses | | | | | effect `own_mf7_finders_keepers` never changed anything |
| Cleansing Heal | 60 uses | | | | | - |
| Take Their Pain | 60 uses | | | | | effect `own_mf7_take_their_pain` never changed anything |
| Push Away | 48 uses | | | | | effect `own_mf7_push_away` never changed anything |
| Hold Firm | 60 uses | | | | | effect `own_hold_firm_2` never changed anything |
| Shadow Ambush | 60 uses | | | | | effect `own_shadow_ambush` never changed anything |
| Ice Lens | 60 uses | | | | | effect `own_ice_lens` never changed anything |
| Sworn Truth | 60 uses | | | | | effect `own_sworn_truth` never changed anything |
| Everywhere at Once | 60 uses | | | | | effect `own_everywhere_at_once_2` never changed anything |
| Mana Step | 60 uses | | | | | effect `own_mana_step_2` never changed anything |
| Mana to Health | 60 uses | | | | | - |
| Charged Blade | 60 uses | | | | | effect `own_charged_blade` never changed anything |
| Two Spells at Once | 60 uses | | | | | effect `own_two_spells_at_once` never changed anything |
| Acid | 60 uses | | | | | effect `own_acid_2` never changed anything |
| Hide Among Doubles | 60 uses | | | | | effect `own_hide_among_doubles_2` never changed anything |
| Conjure Weapon | 60 uses | | | | | effect `own_conjure_weapon` never changed anything |
| Spare Heart | 60 uses | | | | | effect `own_spare_heart` never changed anything |
| Borrow a Turn | 60 uses | | | | | effect `own_borrow_a_turn` never changed anything |
| Teach a Spell | 17 uses | | | | | effect `own_mf7_teach_a_spell` never changed anything |
| Night Hunter | 60 uses | | | | | effect `own_mf7_night_hunter` never changed anything |
| Take Its Shape | 0 uses | | | | | used 0 times, too few to judge: you have beaten no creature yet, so there is no shape to take |
| End All Curses | 60 uses | | | | | - |
| Call Them Back | 0 uses | | | | | used 0 times, too few to judge: nobody at your side is down |
| Set a Task | 60 uses | | | | | effect `own_mf7_set_a_task` never changed anything |
| Whisperwind | 60 uses | | | | | - |

Best, close and worse: the share of the moments it could be used in where it was surely better than every other move, too close to tell, or surely worse. Wins: without the skill, then with it. Adds: what it adds to a fight, where 1 is a whole HP bar, with its margin.

Prerequisite cases, excluded from ordinary use counts and win rates

- Mending Water · 10/10 accepted
- Loosen and Tie · 10/10 accepted
- Side by Side · 10/10 accepted
- Counterspell · 10/10 accepted
- Stop Bleeding · 10/10 accepted
- Wellspring · 10/10 accepted
- Cleansing Heal · 10/10 accepted
- Mana to Health · 10/10 accepted, 8 with a companion effect
- Take Its Shape · 10/10 accepted
- End All Curses · 10/10 accepted
- Call Them Back · 10/10 accepted, 8 with a companion effect

Story effects need a narrative check outside the combat comparison

- Pinned in Light · light_reveal
- High Noon · light_reveal
- Mark of Judgement · light_reveal
- Whisperwind · wind_carry
