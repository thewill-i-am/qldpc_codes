"""Physical regression on a published map, plus independent contraction and clock tests."""
import unittest
import copy
from .model import Screen,baseline,check_wave,np,BITS
from .compare import compare
from .joint import halves
from .train import phase_orbit

class ScreenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.m=Screen(100)

    def test_baseline_map_and_coherent_witness(self):
        m=self.m; W,M=m.propagate(baseline()); r=compare(100,M)
        self.assertLess(r['map_error_phase_aligned'],.001)
        self.assertLess(r['leakage_gram_operator_error'],5e-5)
        self.assertGreater(r['full_worst_witness_overlap_sq'],.999)
        L=W-m.embed@(m.embed.T@W)
        self.assertLess(np.linalg.norm(L.conj().T@L+M.conj().T@M-np.eye(16),2),1e-9)

    def test_joint_and_direct_control_replay(self):
        m=self.m; w=phase_orbit(baseline(),[1.4,-2.3,.6,.52],[0,1]); w['flux'][1]['shape']='quintic'
        w['microwave'][2]['detuning_MHz']+=.3; w['output_calibration_angles_rad'][3]+=.27
        _,M=m.propagate(w,direct_iq={w['microwave'][2]['start_ns']}); raw=halves(m,w,1).conj().T@halves(m,w,0)
        phase=np.exp(1j*(BITS@(2*np.pi*w['physical_duration_ns']*np.asarray(m.freq)-
                     np.sum([r[1] for r in w['frames']],axis=0)-w['output_calibration_angles_rad'])))
        self.assertLess(np.linalg.norm(phase[:,None]*raw-M,2),1e-9)

    def test_reject_changed_slot(self):
        w=baseline(); bad=copy.deepcopy(w); bad['flux'][1]['hold_ns']+=.01
        with self.assertRaises(ValueError): check_wave(bad,w)

if __name__=='__main__': unittest.main()
