"""Read-only postprocessing of archived full four-mode, one-cycle endpoints."""
from scatter import *
from qldpc_study.dynamics import logical_cnot, map_metrics

TARGET=logical_cnot(4,2,3)@logical_cnot(4,0,1)
def metrics(M):
    r=map_metrics(M,TARGET)
    return {k:r[k] for k in ('average_target_overlap','average_final_leakage','worst_final_leakage')}

def breakdown(W,V,M,states):
    residual=W-V@(V.conj().T@W); Q=residual.conj().T@residual
    e,u=np.linalg.eigh(Q); witness=u[:,-1]
    p=(abs(residual)**2).mean(axis=1);pw=abs(residual@witness)**2
    err=np.linalg.norm(Q-(np.eye(16)-M.conj().T@M),2)
    assert err<1e-7, f'loss Gram vs norm deficit: {err:.6g}'
    def top(p,labels,n):return {label(labels[k]):float(p[k]) for k in np.argsort(-p)[:n]}
    return dict(**metrics(M),max_Q_readback_error=err,
        mean_wrong_computational_output=(abs(M*(1-TARGET))**2).sum()/16,
        mean_correct_target_output=(abs(M*TARGET)**2).sum()/16,
        column_loss={label(b):v for b,v in zip(BITS,Q.diagonal().real.tolist())},
        worst_witness_input_weights=top(abs(witness)**2,BITS,6),
        dominant_mean_leaked_levels=top(p,states,10),dominant_worst_leaked_levels=top(pw,states,10),
        mean_residual_weight_level_ge2_by_wire={wire:p[states[:,i]>=2].sum() for i,wire in enumerate(WIRES)})

def main():
    root=ROOT.parent/'qldpc-correlated-noise'; pins=load(DOC/'E9L_2026-11-30_leakage-reset/inputs.json')['sources']; best=source()[1]
    d={}; states=np.indices((9,)*4).reshape(4,-1).T
    for gap in [80,100,120,160]:
        if gap==100:path=next(p for p in pins if p.endswith('cycle_1.npz'))
        elif gap==160:path='results/bb8_q2_fixed_31894aa/d160-full-reference-split-screen/attempt-01/endpoint.npz'
        else:path=next(p for p in pins if f'd{gap}-full' in p and p.endswith('endpoint.npz'))
        pin=sha(root/path)
        if gap==160:
            ck=(root/path).parents[1]/'checkpoint.json'; exported=load(DOC/'E9S_2026-11-30_d160/four-gap-summary.json')
            assert sha(ck)==exported['references']['full/reference'] and pin==load(ck)['artifacts']['attempt-01/endpoint.npz']
        else: assert pin==pins[path]
        with np.load(root/path,allow_pickle=False) as f:
            W,V,M=(f[k] for k in ('states','embedding','computational_map')); assert np.array_equal(TARGET,f['target'])
            assert np.linalg.norm(V.conj().T@W-f['raw_map'],2)<1e-9
            d[gap]=dict(raw_archive=path,sha256=pin,**breakdown(W,V,M,states))
            if gap==100:
                m=best['cycles'][0]['map'];assert np.allclose(M,np.array(m['real'])+1j*np.array(m['imag']),atol=1e-12,rtol=0)
                d[gap]['boundary_trace']=[dict(time_ns=b['time_ns'],mean=b['average_leakage'],worst=b['worst_leakage'],
                    worst_leaked_components=b['worst_leaked_isolated_idle_components'][:3]) for b in best['diagnostics']]
    dump('fixed_readback.json',dict(model='archived full four-mode cycle one, L9 charge cutoff 22, dt .00625 ns',
        archive_root=str(root),wire_order=WIRES,gaps=d))

if __name__=='__main__': main()
