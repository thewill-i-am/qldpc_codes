from pathlib import Path
import numpy as np
import stim
from qldpc_study.decoder_domain import reachable_syndromes
from qldpc_study.window_context import SectorContext
from qldpc_study.e7_sampler import compile_sector,failure_effect


def test_native_converter_and_dem_support_cover_exactly_even_detector_words():
    root=Path(__file__).resolve().parents[1]/'reference/bb8-baseline/qualification'
    expected=np.array([i.bit_count()%2==0 for i in range(65536)])
    for name in ('primary_circuit.stim','z_basis_circuit.stim'):
        circuit=stim.Circuit.from_file(str(root/name)); mask,report=reachable_syndromes(circuit)
        assert report['rank']==15 and report['reachable_count']==32768 and report['detectors_retained']==16
        assert np.array_equal(mask,expected)
        records=np.random.default_rng(8821).integers(0,2,(1024,32)).astype(bool)
        det=circuit.compile_m2d_converter().convert(measurements=records,append_observables=True)[:,:16]
        words=np.sum(det.astype(np.uint32)*(np.uint32(1)<<np.arange(16,dtype=np.uint32)),axis=1)
        assert np.all(mask[words])


def test_off_support_predictions_cannot_change_a_decoded_operator():
    root=Path(__file__).resolve().parents[1]/'reference/bb8-baseline/qualification'
    circuit=stim.Circuit.from_file(str(root/'primary_circuit.stim')); reachable,_=reachable_syndromes(circuit)
    kernel=compile_sector(SectorContext(circuit,(1,0,0,1),'randomize',1.))
    primary=(np.arange(65536)%4).astype(np.uint8); alternate=primary.copy()
    alternate[~reachable]=(alternate[~reachable]+1)%4
    a,_=failure_effect(kernel,primary); b,_=failure_effect(kernel,alternate)
    assert np.linalg.norm(a-b,2)<1e-10
