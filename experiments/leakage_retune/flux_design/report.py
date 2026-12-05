"""Read back frozen files, quantify crossed channels, make the small handoff index."""
from chronology import *
from qldpc_study.dynamics import map_difference
import scipy, subprocess

KEYS=('average_target_overlap','average_final_leakage','worst_final_leakage')
def cross(s,p):
    i=p['node'];m=s.modes[i];a=p['amplitude'];out=[]
    for j in (x for x in range(4) if x!=i):
        for u,v in itertools.product(range(2),repeat=2):
            def det(x):return 1000*(np.diff(m.spectrum(x)[0])[u]-np.diff(s.modes[j].energies)[v])
            row=dict(modes=[WIRES[i],WIRES[j]],transition=[f'{u}{u+1}',f'{v}{v+1}'],idle_detuning_MHz=det(0),plateau_detuning_MHz=det(a))
            if det(0)*det(a)<0:
                x=brentq(det,0,a);_,q=m.spectrum(x);z=q.T@m.charge@q
                y=brentq(lambda z:edge(z,p.get('shape','sin2'))-x/a,0,1)
                row.update(crossing_Phi0=x,rise_time_from_CZ_start_ns=y*p['ramp_ns'],
                           isolated_splitting_2g_MHz=2000*abs(s.couplings_GHz[i,j]*z[u,u+1]*s.modes[j].charge[v,v+1]))
            out.append(row)
    return out

def slot_diag(sim,p):
    n=p['node'];W=sim.Q@sim.flux(p)@sim.Vd;M=sim.V.T@W;X=abs(W-sim.V@M)**2
    levels=sim.states;ids=np.unravel_index(np.argsort(-X,axis=None)[:10],X.shape)
    m,d=sim.s.modes[n:n+2];en,v=m.spectrum(p['amplitude']);delta=1000*(en[2]-en[1]-d.energies[1]);g=1000*abs(sim.s.couplings_GHz[n,n+1]*(v.T@m.charge@v)[1,2]*d.charge[0,1]);freq=np.hypot(delta,2*g)
    return dict(intended_plateau_two_state=dict(delta_MHz=delta,g_MHz=g,beat_period_ns=1000/freq,hold_over_beat_period=p['hold_ns']*freq/1000),
                detunings=cross(sim.s,p),conditional_pi_error_rad_by_spectator=signed_pi(phases(M[None],n))[0].tolist(),
                mean_leak=float(X.sum()/16),worst_leak=float(1-np.linalg.svd(M,compute_uv=False)[-1]**2),
                column_loss={label(b):float(x) for b,x in zip(BITS,X.sum(axis=0))},
                top_input_to_residual_levels=[dict(input=label(BITS[j]),leaked_component=label(levels[k]),probability=X[k,j]) for k,j in zip(*ids)])

def main():
    w0=waveform();_,best=source();fixed=load(OUT/'fixed_readback.json');rows=[];files=[];spectrum={}
    for gap in [80,100,120,160]:
        name=f'warm_start_{gap}.json';wr=load(OUT/name);w=wr['waveform'];assert wr['gap_um']==gap
        assert w.keys()==w0.keys() and all(w[k]==w0[k] for k in ('physical_duration_ns','start_ns','end_ns','events','microwave'))
        for k,p in enumerate(w['flux']):
            a=w0['flux'][k];assert a['node']==p['node'] and p['start_ns']==a['start_ns'] and abs(param(p)-param(a))<1e-12 and p['hold_ns']>=0 and p['ramp_ns']>0
        assert [f[0] for f in w['frames']]==[f[0] for f in w0['frames']]
        assert w0['frames'][1::2]==w['frames'][1::2]
        m=load(OUT/f'polish_{gap}.json')['selected'];old=fixed['gaps'][str(gap)];sim=Replay(gap,4,384)
        portable=Path(__file__).parent/'candidates'/name
        portable.parent.mkdir(exist_ok=True);portable.write_bytes((OUT/name).read_bytes())
        assert sha(portable)==sha(OUT/name)
        files.append(dict(gap_um=gap,candidate=name,portable=str(portable.relative_to(ROOT)),sha256=sha(OUT/name)))
        spectrum[gap]={k:[slot_diag(sim,p) for p in ww['flux']] for k,ww in [('archived',w0),('candidate',w)]}
        with np.load(Path(fixed['archive_root'])/old['raw_archive'],allow_pickle=False) as f: M0=f['computational_map']
        aud={};maps={};wsha=hashlib.sha256(json.dumps(w,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        for ver in sorted(OUT.glob(f'audit_*_{gap}_K*.json')):
            a=load(ver);M=np.array(a['map_real'])+1j*np.array(a['map_imag']);d=a['metrics'];assert d['isometry_defect']<1e-7
            ar='audit_fixed' in ver.name;assert ar or a['waveform_sha256']==wsha
            aud[ver.name]={k:d[k] for k in (*KEYS,'isometry_defect')}
            if ar:aud[ver.name]['archived_map_difference']=map_difference(M,M0)
            maps[ar,a['K']]=(ver.name,M)
        delta={}
        for (ar,k),(fname,M) in maps.items():
            if (ar,k-1) in maps:
                prev,X=maps[ar,k-1];aud[fname]['difference_from_previous_cutoff']=dict(previous=prev,**map_difference(M,X))
            if not ar and (True,k) in maps:
                oldname=maps[True,k][0];delta[f'K{k}']={x:aud[fname][x]-aud[oldname][x] for x in KEYS}
        rows.append(dict(gap_um=gap,archived_full={k:old[k] for k in KEYS},
                         exchange_rwa_fixed=load(OUT/f'chronology_{gap}.json')['archive'],exchange_rwa_warm_start=m,
                         pruned_lab_frame_audits=aud,pruned_lab_candidate_minus_same_model_fixed=delta))
    dump('channels.json',dict(model='four-mode N-conserving isolated CZ, N<=4, 384 midpoint samples/ramp',
        wire_order=WIRES,gaps=spectrum));dump('handoff.json',dict(candidates=files,results=rows,
            scope='warm starts; only the archived fixed-pulse endpoints are full L9 motif results',
            base_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),python=sys.version,
            numpy=np.__version__,scipy=scipy.__version__,source_result=str(source()[0].relative_to(ROOT)),
            source_sha256=sha(source()[0]),workers_max=2,blas_threads=1,
            source_hashes={p.name:sha(p) for p in Path(__file__).parent.glob('*.py')}))

if __name__=='__main__':main()
