"""The kits of MP3's paths, one file for each affinity (docs/specs/affinity-own.md, D-199).

Each affinity has a kit for each path alone and one with both. Where the two do something together, that one
is played again `apart`, without it. A slice adds its file here."""

from own_kits import beast, blood, death, flame, frost, growth, iron, life, shadow, stone, storm, tide, wind

KITS = (
    *shadow.KITS, *wind.KITS, *storm.KITS, *frost.KITS, *growth.KITS, *tide.KITS, *flame.KITS, *iron.KITS,
    *stone.KITS, *beast.KITS, *life.KITS,
    *death.KITS, *blood.KITS,
)  # fmt: skip
