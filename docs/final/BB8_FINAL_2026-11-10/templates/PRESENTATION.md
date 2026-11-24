# Conditional logical risk from a geometry-informed BB8 motif

William Aguilar Calvo and Dan Fiumara · ECSE 6969

- Evidence synthesis through E8V_2026-11-10.
- Geometry → accepted C → full-H dynamics → scoped channel → circuit records → decoder.
- Main result: traceable conditional model study; no unique hardware spacing claim.

---

# Scope: one code, one local physical motif

- BB [[8,2,2]], equivalent to the 2×2 toric realization.
- Eight data carriers + eight check ancillas; three syndrome rounds.
- Physical model: X0,D4,X1,D5 = Stim 8,4,9,5.
- Other slots are explicit ideal Clifford/Pauli-noise boundaries.
- SI1000 p=.001; frozen baseline BP+OSD; Z memory validates the primary X study.

---

# Nominal electrostatic input: accepted, not a convergence certificate

- Glass/top-ground unloaded motif, nominal pair spacing {{nominal_spacing_um}} µm.
- Final selected mesh h={{em_mesh_um}} µm, order{{em_field_order}}.
- Complete signed Maxwell matrix; circuit mutual capacitance = -Cij.
- Owner acceptance does not retrospectively pass historical G4.

![Nominal capacitances](figures/nominal_capacitances.png)

---

# Full charge Hamiltonian and fixed controls

- Keep all six interactions and complete retained cosine/charge operators.
- EJmax/h = [24,18,25,19] GHz; CJ=0 is an approximation.
- Charge cutoff22; L9/L11 and time-step references.
- One-block overlap {{gate_overlap_pct}}%; average/worst leakage {{gate_average_leak_pct}}% / {{gate_worst_leak_pct}}%.
- Gate aspirations remain unmet; numerical fitting is not hardware calibration.

---

# Why simple reductions fail

- Physical leakage can return during repeated motifs.
- Population-only and Pauli reductions lose relevant coherence.
- Inter-sector coherence lower-bound witness reaches {{coherence_lower_bound}}.
- Preserve full-state failures; validate only the intended observable algebra.
- Corrected semantic measurement-index mapping protects flag-sector records.

---

# Correctly positioned records and matched controls

- Replace only the two first-layer local CX edges.
- Retain the other layers before actual measurement/reset.
- Coherent live blocks + local flags; all leakage sectors sampled.
- Product of linear CPTP pair channels matches insertion-site pair states.
- No assertion of universal marginal matching after arbitrary interactions.

![Evidence chain and missing geometry map](figures/evidence_chain.png)

---

# Decoded-risk evidence: exact model and Monte Carlo are different

- {{main_arms}} arms × {{shots_per_arm}} shots = {{main_shots}} retained main records.
- All 32 measurements converted to 16 detectors and two logical outputs.
- Exact finite-reference Born/Clifford/decoder expectations validate sampling.
- Per-arm Wilson95 and simultaneous bands retained; small MC correlation contrasts unresolved.

![Nominal risk](figures/nominal_risk.png)

---

# Actual Hamiltonian coefficients: nonlinear conditional risk

- Five scales 0/.25/.5/.75/1; nine new full-H references, six reused endpoints.
- Fixed modes, preparation, controls, noise and decoder.
- Zero-coupling ratios {{coefficient_ratio_range}}; no factor-two registered point.
- {{resolved_contrasts}}/120 working resolved; {{subfloor_contrasts}} sub-floor.
- Coefficient a is not the software channel-mixture s and not distance.

![Coupling-risk grid](figures/coupling_risk.png)

---

# BP+LSD secondary analysis: paired, fixed and unresolved

- Reuse all {{main_shots}} records; no new shots or decoder tuning.
- {{paired_arms}} simultaneous paired intervals include zero; Holm rejections {{holm_rejections}}.
- Decisions differ on {{decision_differences_x}} / {{decision_differences_z}} supported X/Z words.
- {{reachable_syndromes}} valid words, rank15; all sixteen detectors retained.
- Native off-support sentinel/completion is certified unobservable.

![Paired decoder differences](figures/paired_decoders.png)

---

# Why no safe spacing is reported

- Audited geometry distances: {{geometry_spacings_um}} µm.
- Current accepted-stack EM inputs: {{accepted_em_count}} nominal matrix.
- Mesh h={{em_mesh_um}} µm is not device spacing {{nominal_spacing_um}} µm.
- No validated C(distance) relation or justified inverse pL(distance).
- safe_spacing_um = null; no hardware threshold or larger-code inference.

---

# Reproducibility and evidence tiers

- Report/tables/figures rebuild from versioned compact evidence.
- Source inventory and claim ledger identify exact authoritative fields.
- Full raw replay is separate and requires ignored hash-inventoried arrays.
- Historical EM, reduction and input-domain failures remain visible.
- Semantic record and native decoder support corrections are explicit.

---

# Conclusions and physical work still open

- Scoped coherent/flag interface and conditional decoder-risk chain demonstrated.
- Correlation effects depend on memory/context/decoder; no universal worsening.
- No factor-two point in the registered range; no unique spacing inference.
- Open: geometry transfer, loading, physical leakage response, timing/decoherence and later Hamiltonian reuse.
- Final report and complete evidence index accompany these slides.
