"""Rule registry. Each rule declares which style moods it suits, so a calm
style never gets a frantic rule (and vice versa)."""
from . import arcs, escape, grow, multiply, orbits, pendulum, shatter

MECHANICS = {
    "multiply": multiply.simulate,
    "pendulum": pendulum.simulate,
    "arcs": arcs.simulate,
    "shatter": shatter.simulate,
    "orbits": orbits.simulate,
    "grow": grow.simulate,
    "escape": escape.simulate,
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
}
