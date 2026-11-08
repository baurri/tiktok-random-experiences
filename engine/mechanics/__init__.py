"""Rule registry. Each rule declares which style moods it suits, so a calm
style never gets a frantic rule (and vice versa)."""
from . import arcs, multiply, pendulum, shatter

MECHANICS = {
    "multiply": multiply.simulate,
    "pendulum": pendulum.simulate,
    "arcs": arcs.simulate,
    "shatter": shatter.simulate,
}

# moods: "calm" | "balanced" | "energetic"
MOODS = {
    "multiply": {"calm", "balanced", "energetic"},
    "pendulum": {"calm", "balanced", "energetic"},
    "arcs": {"calm", "balanced", "energetic"},
    "shatter": {"calm", "balanced", "energetic"},
}
