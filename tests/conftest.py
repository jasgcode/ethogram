from hypothesis import settings

# `uv run pytest --hypothesis-profile=crosshair` searches each property with CrossHair's solver
# (symbolic execution over z3) in place of random examples. It is slower; the default profile runs
# on every `uv run pytest`.
settings.register_profile("crosshair", backend="crosshair", deadline=None)
