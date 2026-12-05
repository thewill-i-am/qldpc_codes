"""Read back frozen pilots, independently parse the physical pulses, bind evidence."""
from pathlib import Path
import argparse
import sys
sys.dont_write_bytecode=True
from .model import ROOT,HERE,OUT,KEYS,FIELD,TAU,np,load,digest,offsets
from .train import write

def difference(M,A):
    Q=np.eye(16)-M.conj().T@M; q=np.eye(16)-A.conj().T@A
    _,V=np.linalg.eigh(Q); _,v=np.linalg.eigh(q)
    return dict(map_op_norm_global_phase_aligned=float(np.linalg.norm(A*np.exp(-1j*np.angle(np.vdot(M,A)))-M,2)),
                leakage_gram_op_norm_difference=float(np.linalg.norm(q-Q,2)),worst_witness_overlap_sq=float(abs(np.vdot(v[:,-1],V[:,-1]))**2))

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--out',type=Path,required=True); a=ap.parse_args(); out=a.out.resolve()
    assert (out.is_relative_to(OUT.resolve()) or out.parent==HERE) and not out.exists()
    valid=HERE.parent/'validation'; sys.path.insert(0,str(valid)); from spec import check_wave,archived_wave
    ref=archived_wave(); rows=[]
    for p in sorted((HERE/'pilots').glob('gap*.json')):
        r=load(p); gap=r['gap_um']; w=r['waveform']; pulses=check_wave(w,ref); details=[]
        for f,phys in zip(w['flux'],pulses):
            c=np.array(f[FIELD]); u=(np.arange(1201)+.25)/1202; t=f['start_ns']+f['ramp_ns']+f['hold_ns']*u
            phys_err=max(abs(np.array([phys.value(v) for v in t])-f['amplitude']-offsets(c,u)[0])); assert phys_err<3e-13
            dt=f['hold_ns']/(len(c)-1); details.append(dict(anchors=len(c),amplitude=f['amplitude'],ramp_ns=f['ramp_ns'],hold_ns=f['hold_ns'],
                signed_correction_range=[float(min(c)),float(max(c))],interval_ns=dt,peak_hold_slew_Phi0_per_ns=float(max(abs(np.diff(c)))*np.pi/(2*dt)),
                independent_physical_flux_max_error=phys_err))
        record=dict(gap_um=gap,candidate_path=str(p.relative_to(ROOT)),candidate_sha256=digest(p),fine_screen=r['fine_screen_metrics'],source=r['training_source'],controls=details,
                    baseline=load(OUT/f'baseline{gap}/full_archive.json'),sampling=load(ROOT/r['convergence_source']/'convergence.json'))
        # Existing v1 evidence is immutable; check waveform identity before attaching a holdout.
        if 'lab_source' in r:
            lab=ROOT/r['lab_source']; assert load(lab/'input.json')['waveform']==w; d=load(lab/'lab.json')
            record['independent_pruned']=dict(metrics={k:d['diagnostics'][k] for k in KEYS},K=d['K'],seconds=d['seconds'],sha256=digest(lab/'lab.json'))
        t=OUT/(f'tensor{gap}' if p.stem.endswith('_v1') else f'tensor_margin{gap}')
        if (t/'result.json').is_file():
            d=load(t/'result.json'); assert load(t/'input.json')['waveform']==w
            knots={w['start_ns'],w['end_ns'],*(r[0] for r in w['frames'])}
            for pulse in pulses: knots.update(pulse.knots())
            for pulse in w['microwave']: knots.update((pulse['start_ns'],pulse['start_ns']+pulse['duration_ns']))
            expected=int(np.ceil(np.diff(sorted(knots))/d['dt_ns']).sum()); assert expected==d['steps']
            record['tensor_check']=dict(metrics={k:d['readback']['gate']['metrics'][k] for k in KEYS},dt_ns=d['dt_ns'],levels=d['levels'],status=d['status'],
                    seconds=d['seconds'],steps=expected,peak_RSS_MiB=d['peak_RSS_MiB'],gram_error=d['readback']['leakage_gram_error'],source=str(t.relative_to(ROOT)),result_sha256=digest(t/'result.json'))
            with np.load(t/'endpoint.npz',allow_pickle=False) as ep, np.load(ROOT/r['convergence_source']/'finest.npz',allow_pickle=False) as fine:
                M=ep['computational_map']; record['tensor_check']['fine_screen_readback']=difference(M,fine['M'])
            t2=OUT/f'tensor{gap}_timecheck'
            if p.stem.endswith('_v1') and (t2/'result.json').is_file():
                d2=load(t2/'result.json'); assert load(t2/'input.json')['waveform']==w
                with np.load(t2/'endpoint.npz',allow_pickle=False) as ep:
                    record['second_tensor_grid']=dict(metrics={k:d2['readback']['gate']['metrics'][k] for k in KEYS},dt_ns=d2['dt_ns'],
                        seconds=d2['seconds'],source=str(t2.relative_to(ROOT)),result_sha256=digest(t2/'result.json'),comparison=difference(M,ep['computational_map']))
        rows.append(record)
    write(out,dict(cases=rows,physical_parser_sha256=digest(valid/'spec.py'),pulse_definition_sha256=digest(valid/'plateau.py')))
    for r in rows: print(r['gap_um'],r['fine_screen'],r.get('tensor_check',{}).get('metrics'),flush=True)

if __name__=='__main__': main()
