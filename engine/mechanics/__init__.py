"""Rule registry. Each rule declares which style moods it suits, so a calm
style never gets a frantic rule (and vice versa)."""
from . import arcs, battle, chain, drops, escape, grow, multiply, orbits, pendulum, shatter, spiro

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
}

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
}
