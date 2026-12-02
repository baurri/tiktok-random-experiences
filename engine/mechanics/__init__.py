"""Rule registry. Each rule declares which style moods it suits, so a calm
style never gets a frantic rule (and vice versa)."""
from . import arcade, arcade2, arcs, battle, battles, chain, drops, escape, grow, illusions, multiply, orbits, pendulum, series, shatter, spiro

MECHANICS = {
    "multiply": multiply.simulate,
    "pendulum": pendulum.simulate,
    "arcs": arcs.simulate,
    "shatter": shatter.simulate,
    "orbits": orbits.simulate,
    "grow": grow.simulate,
    "escape": escape.simulate,
    "spiro": spiro.simulate,
    "chain": chain.simulate,
    "drops": drops.simulate,
    "battle": battle.simulate,
    "spiral": illusions.simulate_spiral,
    "chaser": illusions.simulate_chaser,
    "afterimage": illusions.simulate_afterimage,
    "territory": battles.simulate_territory,
    "royale": battles.simulate_royale,
    "race": battles.simulate_race,
    "zone": battles.simulate_zone,
    "waves": battles.simulate_waves,
    # "what happens next?" game-ad formats (Nov 2026)
    "horde": arcade.simulate_horde,
    "crowd": arcade.simulate_crowd,
    "pixels": arcade.simulate_pixels,
    "merge": arcade.simulate_merge,
    "bricks": arcade.simulate_bricks,
    "tower": arcade2.simulate_tower,
    "ballrun": arcade2.simulate_ballrun,
    "elim": arcade2.simulate_elim,
    "sort": arcade2.simulate_sort,
    "guess": arcade2.simulate_guess,
    # daily numbered counting series "Desafio da contagem #N" (Dec 2026); takes an episode number
    "contagem": series.simulate_series,
}

# Rules kept in the code (old videos can still re-render) but never planned again.
# Optical illusions and battle royale were tried and dropped from the portfolio (Nov 2026).
DISABLED = {"spiral", "chaser", "afterimage", "royale"}
# The daily numbered counting series (Dec 2026): planned only by the series rule in
# app/planner.py (one episode a day in the series slot), never by the rotation.
SERIES = series.KEY
ACTIVE = [m for m in MECHANICS if m not in DISABLED and m != SERIES]

ALL = {"calm", "balanced", "energetic"}
# moods: "calm" | "balanced" | "energetic"
MOODS = {
    "multiply": ALL,
    "pendulum": ALL,
    "arcs": ALL,
    "shatter": ALL,
    "orbits": ALL,
    "grow": ALL,
    "escape": {"balanced", "energetic"},
    "spiro": ALL,
    "chain": {"balanced", "energetic"},
    "drops": ALL,
    "battle": ALL,
    "spiral": ALL,
    "chaser": ALL,
    "afterimage": ALL,
    "territory": ALL,
    "royale": ALL,
    "race": ALL,
    "zone": ALL,
    "waves": ALL,
    "horde": ALL,
    "crowd": ALL,
    "pixels": ALL,
    "merge": ALL,
    "bricks": ALL,
    "tower": ALL,
    "ballrun": ALL,
    "elim": ALL,
    "sort": ALL,
    "guess": ALL,
    "contagem": ALL,
}
