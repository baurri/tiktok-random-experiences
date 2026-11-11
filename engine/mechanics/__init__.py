"""Rule registry. Each rule declares which style moods it suits, so a calm
style never gets a frantic rule (and vice versa)."""
from . import arcs, battle, battles, chain, drops, escape, grow, illusions, multiply, orbits, pendulum, shatter, spiro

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
}

# Rules kept in the code (old videos can still re-render) but never planned again.
# Optical illusions and battle royale were tried and dropped from the portfolio (Nov 2026).
DISABLED = {"spiral", "chaser", "afterimage", "royale"}
ACTIVE = [m for m in MECHANICS if m not in DISABLED]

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
}
