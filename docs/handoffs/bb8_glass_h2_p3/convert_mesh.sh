#!/bin/sh
# Convert only. This script does not launch a solver.
set -eu
cd "$(dirname "$0")"
command -v ElmerGrid >/dev/null 2>&1 || { echo "Install ElmerGrid to convert; Gmsh viewing needs no conversion." >&2; exit 1; }
test ! -e elmer_mesh || { echo "elmer_mesh already exists; refusing to overwrite it." >&2; exit 1; }
ElmerGrid 14 2 layered.msh -out elmer_mesh -scale 0.001 0.001 0.001
mkdir -p elmer_results
echo "Conversion finished. Verify all body/boundary IDs against physical_groups.csv."
echo "The .sif is an unvalidated draft. No Elmer solve has been launched."
