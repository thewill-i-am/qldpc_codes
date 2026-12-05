"""Geometry-specific, four-island BB8 leakage training screen."""

def __getattr__(name):
    if name in ('Screen','baseline','reference'):
        from . import model
        return getattr(model,name)
    raise AttributeError(name)

__all__=['Screen','baseline','reference']
