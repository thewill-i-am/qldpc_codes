"""Smooth, slot-preserving flux-hold optimization for the BB8 two-CNOT endpoint."""

def __getattr__(name):
    if name in ('Modulated','seed','with_zeros','validate'):
        from . import model
        return getattr(model,name)
    raise AttributeError(name)

__all__=['Modulated','seed','with_zeros','validate']
