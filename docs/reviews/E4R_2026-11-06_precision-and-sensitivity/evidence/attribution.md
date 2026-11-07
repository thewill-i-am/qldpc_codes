# Saved-matrix contribution tables

Reference: h8/p2; target: h5/p2, fixed geometry and enclosure. Units: fF and kHz.
Each off-diagonal coordinate changes both symmetric entries and is counted once.
Shares use absolute contributions, not the strongly cancelling net movement.

| Maxwell entry | Delta C (fF) | X0--X1 contribution (kHz) | Absolute share (%) | D4--D5 contribution (kHz) | Absolute share (%) |
|---|---:|---:|---:|---:|---:|
| C[X0,X0] | -1.955303 | -1542.807 | 46.40 | -2.831 | 0.09 |
| C[X0,D4] | +0.075492 | +6.180 | 0.19 | -5.779 | 0.18 |
| C[X0,X1] | +0.006116 | -65.904 | 1.98 | -0.191 | 0.01 |
| C[X0,D5] | +0.001101 | -1.296 | 0.04 | +0.647 | 0.02 |
| C[D4,D4] | -2.002046 | -1.318 | 0.04 | -1573.774 | 47.91 |
| C[D4,X1] | +0.000942 | -0.946 | 0.03 | +0.471 | 0.01 |
| C[D4,D5] | +0.006088 | -0.669 | 0.02 | -56.380 | 1.72 |
| C[X1,X1] | -2.025137 | +1635.844 | 49.20 | +3.916 | 0.12 |
| C[X1,D5] | +0.084641 | -25.335 | 0.76 | +7.438 | 0.23 |
| C[D5,D5] | -2.037076 | +44.567 | 1.34 | +1633.285 | 49.72 |

| Diagnostic pair | Observed delta (kHz) | Linearized sum (kHz) | Unassigned residual (kHz) | Sum of absolute contributions (kHz) |
|---|---:|---:|---:|---:|
| X0--X1 | +49.364 | +48.314 | +1.050 | 3324.867 |
| D4--D5 | +7.332 | +6.803 | +0.530 | 3284.711 |
| X0--D5 | +0.054 | +0.067 | -0.013 | 61.486 |
| D4--X1 | +0.430 | +0.420 | +0.011 | 71.262 |

## Largest saved padding movement

Bottom padding x1.5 versus h8/p2, X0--X1. This comparison also remeshes.
The three largest absolute contributions are shown; the remaining seven are summed with signs.

| Entry/group | Contribution (kHz) | Absolute share (%) |
|---|---:|---:|
| C[X1,X1] | +110.419 | 53.77 |
| C[X0,X1] | +67.897 | 33.06 |
| C[X1,D5] | +9.590 | 4.67 |
| Remaining seven (signed sum) | +5.571 | 8.50 |

Observed: +200.916 kHz; linearized: +193.476 kHz; residual: +7.440 kHz.

The full CSVs retain all ten entries, four diagnostic pairs and seven comparisons.
These are local coordinate attributions of observed differences, not certified errors or a spatial refinement prescription.
