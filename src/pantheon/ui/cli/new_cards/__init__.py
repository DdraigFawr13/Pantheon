"""The words on the cards of the affinities of MF15, a file for each (D-247; docs/specs/new-affinities.md)."""

from pantheon.ui.cli.new_cards import arcane, conjuring, force, illusion, poison, sand, summoning, time

ALL = tuple(m.WORDS for m in (force, arcane, poison, sand, illusion, conjuring, summoning, time))
