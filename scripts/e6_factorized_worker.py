"""Validated exact no-parasitic pair propagation; full arm stays in original worker."""

from pathlib import Path
import os
import resource
import sys
import time
from dataclasses import replace
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha,model
sys.path.insert(0,str(ROOT/'src'))


def run_factorized(payload):
    if payload['job']['arm']=='full':
        from e6_transfer_worker import run_transfer
        return run_transfer(payload)
    from cz_local_loop_worker import make_local_context
    from qldpc_study.memory_dynamics import ContinuousPropagator,shifted_cycle
    from qldpc_study.stationary_propagation import SegmentContext
    from qldpc_study.reset_transfer import lift_data_columns,prepare_reset_data
    from qldpc_study.factorized_control import evolve_factorized,pair_system
    from scipy.sparse import eye,kron
    started=time.monotonic()
    plan=payload['plan']
    job=payload['job']
    directory=Path(payload['directory'])
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        for name,digest in {**plan['sources'],**plan['inputs']}.items():
            assert sha(ROOT/name)==digest,name
        with np.load(ROOT/plan['basis_file']) as data:
            Q=data['basis'][:,:plan['reference_rank']]
        n=job['levels']
        if n!=9:
            Q=lift_data_columns(Q,9,n)
        W=prepare_reset_data(Q,n)
        source=load(ROOT/job['first_result'])
        item=source['best']['archives'][0]
        path=(ROOT/job['first_result']).parent/item['file']
        assert sha(path)==item['sha256']
        with np.load(path) as data:
            V=data['embedding']
        base,_=make_local_context(None,plan['inherited'],plan['inherited']['base_variant'])
        angles=np.array(plan['inherited']['common_output_angles_rad'])+plan['inherited']['base_extra_angles']
        context=shifted_cycle(base,1,angles)
        offsets=np.array(source['best']['cycles'][0]['frame_offsets_rad'])
        system=model(plan['inherited']['physical_plan'],n,22,arm='no_parasitic')
        settings=load(ROOT/'configs/e5_stationary_acceleration.json')
        validation=None
        if job['kind']=='factorized_validation':
            context=SegmentContext(context.start_ns,context.start_ns+40,flux=context.flux,microwave=context.microwave,
                frames=[(t,a) for t,a in context.frames if t==context.start_ns])
            direct=ContinuousPropagator(system,settings).cycle(context,W,V,job['dt'],offsets,base.start_ns)
            same=evolve_factorized(system,context,W,job['dt'],offsets,settings,force_split=True)
            difference=float(np.linalg.norm(direct['states']-same['states'],2))
            identity=eye(n*n,format='csr')
            H=system.sparse_hamiltonian()
            pairH=kron(pair_system(system,(0,1)).sparse_hamiltonian(),identity)+kron(identity,pair_system(system,(2,3)).sparse_hamiltonian())
            residual=H-pairH
            defect=float(np.linalg.norm(residual.data))
            criteria=load(ROOT/'configs/e6_reset_transfer_recovery.json')['validation']
            assert difference<=criteria['same_split_operator_tolerance']
            assert defect<=criteria['Hamiltonian_Frobenius_tolerance']
            validation=dict(status='PASS',same_split_operator_difference=difference,Hamiltonian_Frobenius_difference=defect,
                qualifier='Same-split comparison tests exact factorization at full retained size and carried frames. Constant pair segments in subsequent jobs use complete finite-pair eigensystems, not a truncation.')
            np.savez_compressed(attempt/'factorization_validation.npz',direct=direct['states'],same_split=same['states'])
        factorized_started=time.monotonic()
        result=evolve_factorized(system,context,W,job['dt'],offsets,settings)
        factorized_seconds=time.monotonic()-factorized_started
        file=attempt/'transition.npz'
        np.savez_compressed(file,states=result['states'],input_basis=Q,prepared_states=W,
            pair01=result['unitaries'][0],pair23=result['unitaries'][1])
        output=dict(status='PASS',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            best=dict(archive=str(file.relative_to(directory)),sha256=sha(file),isometry_defect=result['isometry_defect'],
                steps=result['steps'],stationary_segments=result['stationary_segments'],start_ns=context.start_ns,end_ns=context.end_ns,
                initial_offsets_rad=offsets.tolist(),final_offsets_rad=result['offsets'].tolist(),validation=validation,
                metrics=dict(duration_ns=context.end_ns-context.start_ns),method=result['scope'],factorized_seconds=factorized_seconds),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as exc:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        output=dict(status='FAIL',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],
            error=f'{type(exc).__name__}: {exc}',worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',output)
    if output['status']=='PASS':
        save(directory/'result.json',output)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return output
