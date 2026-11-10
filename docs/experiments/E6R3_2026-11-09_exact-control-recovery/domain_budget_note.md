# Input-budget delivery audit

The original total-budget search selects rank16/L5 and passes its aggregate criteria. It does not meet the separately configured 1e-05 initial input-compression target. Requiring that target as well selects **rank20/L5**, recommended for delivery. The original review and library remain unchanged; this is a stricter representation on the same physical trajectories.

Paired finite-reference comparison bound: 5.45103437e-06; working bound including observed numerical margins: 3.07038039e-05, versus 8e-5. Zero resolved relative failures. Cumulative execution including this audit: 22281.267 s / 28800 s.

See [review](domain_budget_review.json), [recommended library](domain_budget_instrument_library.json) and [base two-block report](note.md). No hardware or full-round validation is inferred.
