"""Independent readback of a frozen full-H Q2 computational map."""
from .model import ROOT,KEYS,TARGET,reference,anchor_path,load,np,digest,map_metrics

def compare(gap,M,archive=None):
    source,ref=reference(gap); result=dict(source=source,full_archive=ref,
             signed_errors={k:map_metrics(M,TARGET)[k]-ref[k] for k in KEYS})
    if gap==100:
        path=anchor_path(); z=load(path)['best']['cycles'][0]['map']; A=np.array(z['real'])+1j*np.array(z['imag'])
    elif archive:
        run='bb8_q2_fixed_31894aa' if gap==160 else 'bb8_q2_fixed_395d887'
        path=archive/'results'/run/f'd{gap}-full-basis-split-screen/attempt-01/endpoint.npz'
        with np.load(path,allow_pickle=False) as data:
            V,W=data['embedding'],data['states']; A=data['computational_map']; raw=V.conj().T@W
            if not np.array_equal(data['target'],TARGET) or np.linalg.norm(raw-data['raw_map'],2)>1e-9: raise ValueError('wrong Q2 arrays')
    else: return result
    m=map_metrics(A,TARGET)
    if max(abs(m[k]-ref[k]) for k in KEYS)>1e-8: raise ValueError('archive metric mismatch')
    Q=np.eye(16)-A.conj().T@A; q=np.eye(16)-M.conj().T@M
    eig,vec=np.linalg.eigh(Q); pred,wit=np.linalg.eigh(q)
    result.update(map_source=str(path),map_source_sha256=digest(path),
        map_error_phase_aligned=float(np.linalg.norm(M*np.exp(-1j*np.angle(np.vdot(A,M)))-A,2)),
        leakage_gram_operator_error=float(np.linalg.norm(q-Q,2)),full_leakage_spectrum=eig.tolist(),
        screen_leakage_spectrum=pred.tolist(),full_worst_witness_overlap_sq=float(abs(np.vdot(wit[:,-1],vec[:,-1]))**2),
        screen_leakage_on_full_worst_input=float((vec[:,-1].conj()@q@vec[:,-1]).real))
    return result
