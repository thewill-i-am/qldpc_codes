"""Semantic measurement-index alignment across flag-dependent deferred wires."""

from .window_context import evaluate as _evaluate


class RecordAligned:
    def __init__(self,context,canonical_records):
        self.context=context
        self.positions={wire:i for i,wire in enumerate(canonical_records)}

    def __getattr__(self,name):
        return getattr(self.context,name)

    def response(self,records=(),data=(),window=False):
        actual=tuple(self.context.records[self.positions[q]] for q in records)
        return self.context.response(actual,data,window)


def evaluate(contexts,moments):
    canonical=contexts[0].records
    assert all(len(c.records)==len(canonical) for c in contexts)
    return _evaluate([RecordAligned(c,canonical) for c in contexts],moments)
