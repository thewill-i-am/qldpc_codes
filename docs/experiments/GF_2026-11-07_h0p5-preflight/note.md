# Requested 0.5 um glass mesh: planar preflight

**Outcome: not feasible for a p3 solve on this workstation. No 3D mesh or PDE
solve was launched.** The owner subsequently selected a 4 um size for the next
preflight; this record remains preserved.

The requested 0.5 um near-edge size was generated with the existing 20 um-wide
fine band, 250 um far size and original 23 vertical intervals. Signal polygons,
materials, physical stack and numerical exterior were unchanged. This is a new
local planar mesh, not imported evidence or a completed EM extraction.

Gmsh 4.15.2 produced 1,087,702 planar vertices and 2,175,322 triangles in a
33.23 s preflight. Exact topology formulas for the existing three-tetrahedron
prism split give **150,097,218 tetrahedra**, **685,234,900 global H1 p3 DoF**,
2,799,658,923 ND p3 DoF and 3,615,396,204 RT p3 DoF. These are prospective
dimensions before essential-boundary elimination, not allocated solver arrays.

Scaling the measured h12/p3 summed peak RSS by the H1 dimension ratio gives an
illustrative **4071.3 GiB (3.98 TiB)**, compared with about 43 GiB available on
the 60 GiB host. This is not a fitted cost model, certified minimum or upper
bound. Auxiliary spaces, conditioning and setup may scale differently. The
300-fold dimension increase nevertheless makes this unsuitable for a speculative
full assembly on the current host. Spare memory on the 12 um case does not imply
capacity for a 24-fold reduction in near-edge length across the same fine band.

The topology formula was regression-tested against explicitly extruded adjacent
prisms. Raw planar mesh bytes are under the matching ignored `results/` run;
`forecast.json` records their SHA-256. The exact forecasting source used for this
attempt is preserved here before adding CLI parameters for the later 4 um check.
No convergence threshold or historical result was changed. This preflight
provides no new capacitance, Hamiltonian or physical-QEC conclusion.
