"""Control comparisons for the single-wire virtual Z updates, no further selection."""
from chronology import *

def main():
    rows={}
    for gap in [80,100,120,160]:
        s=Replay(gap,5,160);w0=waveform();w=load(OUT/f'warm_start_{gap}.json')['waveform']
        A,_=s.evolve(w0);basefit=fit(A)
        B,_=s.evolve(dict(w,frames=w0['frames'],output_calibration_angles_rad=w0['output_calibration_angles_rad']))
        C,_=s.evolve(dict(w,output_calibration_angles_rad=w0['output_calibration_angles_rad']))
        D,_=s.evolve(w)
        saved=load(OUT/f'polish_{gap}.json')['selected'];assert abs(metrics(D)['average_target_overlap']-saved['average_target_overlap'])<2e-11
        rows[gap]=dict(fixed=metrics(A),fixed_with_output_Z_refit=metrics(np.exp(-1j*(BITS@basefit))[:,None]*A),
            new_flux_with_archived_frames=metrics(B),new_flux_with_CZ_compensation_only=metrics(C),frozen_candidate=metrics(D),
            fixed_output_Z_refit_rad=basefit.tolist(),CZ_end_deltas_rad=[(np.array(w['frames'][k][1])-w0['frames'][k][1]).tolist() for k in (0,2)],
            output_deltas_rad=(np.array(w['output_calibration_angles_rad'])-w0['output_calibration_angles_rad']).tolist())
    dump('frame_ablation.json',dict(model='exchange/drive-RWA N<=5 full-sequence surrogate, 160 midpoint samples/rise',gaps=rows))
if __name__=='__main__':main()
