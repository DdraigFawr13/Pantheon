"""The kits of MP3's paths, one file for each affinity (docs/specs/affinity-own.md, D-199).

Each affinity has a kit for each path alone and one with both. Where the two do something together, that one
is played again `apart`, without it. A slice adds its file here."""

from own_kits import (
    adapted_s2,
    adapted_s3,
    adapted_s6,
    adapted_s7,
    adapted_s11,
    adapted_s12,
    beast,
    binding,
    blood,
    death,
    flame,
    frost,
    growth,
    iron,
    joined,
    joined_second,
    life,
    light,
    mind,
    promises,
    shadow,
    song,
    space,
    spirit,
    stone,
    storm,
    tide,
    wind,
)  # fmt: skip

KITS = (
    *shadow.KITS, *wind.KITS, *storm.KITS, *frost.KITS, *growth.KITS, *tide.KITS, *flame.KITS, *iron.KITS,
    *stone.KITS, *beast.KITS, *life.KITS,
    *light.KITS, *mind.KITS,
    *death.KITS, *blood.KITS,
    *binding.KITS, *song.KITS,
    *spirit.KITS, *space.KITS,
    *joined.KITS,
    *joined_second.KITS,
    *adapted_s2.KITS,
    *adapted_s3.KITS,
    *adapted_s6.KITS,
    *adapted_s7.KITS,
    *adapted_s11.KITS,
    *promises.KITS,
    *adapted_s12.KITS,
)  # fmt: skip
