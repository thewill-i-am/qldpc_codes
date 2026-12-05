"""Small independent checks on degeneracies, physical interpolation and the box step."""
import unittest
import sys
from .model import HERE,FIELD,TAU,np,exact_gates,offsets,load,with_zeros
from scipy.linalg import expm_frechet

class Kernels(unittest.TestCase):
    def test_degenerate_frechet(self):
        rng=np.random.default_rng(53); A=np.diag([0.,0.,1.2,2.3,2.3]); R=rng.normal(size=A.shape); B=R+R.T; dt=2.37
        def sp(x,der=0):
            return np.broadcast_to(B,(len(x),*B.shape)) if der else A+x[:,None,None]*B
        g,d=exact_gates(sp,np.array([0.,.012]),dt,True)
        for k,x in enumerate((0.,.012)):
            ref,dp=expm_frechet(-1j*TAU*dt*(A+x*B),-1j*TAU*dt*B)
            self.assertLess(np.linalg.norm(ref-g[k]),2e-12); self.assertLess(np.linalg.norm(dp-d[k]),1e-10)

    def test_freeze_contract_and_optional_field(self):
        sys.path.insert(0,str(HERE.parent/'validation')); from spec import check_wave,archived_wave
        w=load(HERE/'pilots/gap160_v1.json')['waveform']; c=w['flux'][0].pop(FIELD); checked=with_zeros(w)
        self.assertEqual(checked['flux'][1][FIELD],w['flux'][1][FIELD]); self.assertEqual(set(checked['flux'][0][FIELD]),{0.})
        w['flux'][0][FIELD]=c; ps=check_wave(w,archived_wave()); u=np.linspace(0.,1.,799)
        for f,p in zip(w['flux'],ps):
            t=f['start_ns']+f['ramp_ns']+u*f['hold_ns']; ref=np.array([p.value(v) for v in t]); self.assertLess(max(abs(f['amplitude']+offsets(f[FIELD],u)[0]-ref)),1e-12)

    def test_worst_direction_bundle(self):
        from .conic import step
        L=np.diag([.09,.12]).astype(complex); dL=np.zeros((2,2,2),complex); dL[0,0,0]=-.09; dL[1,1,1]=-.12
        dx,_=step(L,np.zeros((16,16),complex),dL,np.zeros((2,16,16),complex),np.full(2,-1.),np.ones(2),np.zeros(2),np.eye(2)*1e-5,
                  goal=.999,penalty=8,meanweight=.3,damping=1e-7)
        self.assertTrue(np.all(dx<=1)); self.assertLess(np.linalg.norm(L+np.einsum('i,ijk->jk',dx,dL),2)**2,1e-6)

if __name__=='__main__': unittest.main()
