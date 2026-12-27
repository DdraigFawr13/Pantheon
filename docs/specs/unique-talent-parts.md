# The parts of the unique Talents (MF18.S11c)

- **Status:** Approved by the owner 2026-12-27 (round `audit-veto-unique-talents-1`: no veto, all three findings agreed), and built in S11d (D-261).
- **The texts are in `world/data/unique_talents.yaml` now,** word for word: 54 moments, 54 changes and 54 gifts, two of each for every affinity. That file is their one home, with the pairs that are never dealt and those that work once a fight.
- **What each does** is code, by its id: `src/pantheon/engine/unique/moments.py` and `src/pantheon/engine/unique/changes.py`.
- **Read with it:** `unique-talents.md` (how the parts go together), `docs/playtests/unique-talents-parts-2026-12-27.md` (the first fights) and `docs/playtests/unique-talents-build-2026-12-27.md` (every pair in the built engine).
- **To change a text or add a part:** edit the yaml; a new part also needs its rule and a test in `tests/engine/unique/`, which fail until each has one. Then measure its pairs again.
