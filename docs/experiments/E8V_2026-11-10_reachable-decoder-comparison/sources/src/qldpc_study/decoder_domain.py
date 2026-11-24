"""Exact classical detector support; no redundant check or record is removed."""

import numpy as np


def span_mask(vectors,bits=16):
    basis={}
    for original in vectors:
        value=int(original)
        while value:
            pivot=value.bit_length()-1
            if pivot in basis: value^=basis[pivot]
            else: basis[pivot]=value; break
    values=np.array([0],dtype=np.uint32)
    for value in basis.values(): values=np.r_[values,values^np.uint32(value)]
    mask=np.zeros(1<<bits,dtype=bool); mask[values]=True
    return mask,list(basis.values())


def reachable_syndromes(circuit):
    converter=circuit.compile_m2d_converter()
    measurements=circuit.num_measurements
    zero=converter.convert(measurements=np.zeros((1,measurements),dtype=bool),append_observables=True)[0,:16]
    assert not np.any(zero)
    rows=converter.convert(measurements=np.eye(measurements,dtype=bool),append_observables=True)[:,:16]
    vectors=np.sum(rows.astype(np.uint32)*(np.uint32(1)<<np.arange(16,dtype=np.uint32)),axis=1)
    mask,basis=span_mask(vectors)
    error_vectors=[]
    for instruction in circuit.detector_error_model(decompose_errors=False).flattened():
        if instruction.type!='error' or instruction.args_copy()[0]==0: continue
        value=0
        for target in instruction.targets_copy():
            if target.is_relative_detector_id(): value^=1<<target.val
        error_vectors.append(value)
    dem_mask,dem_basis=span_mask(error_vectors)
    assert np.array_equal(mask,dem_mask)
    return mask,dict(rank=len(basis),reachable_count=int(mask.sum()),binary_pattern_count=65536,
        converter_basis=basis,measurement_error_vectors=list(map(int,vectors)),baseline_DEM_rank=len(dem_basis),
        converter_and_DEM_support_equal=True,detectors_retained=16,measurements_retained=measurements)
