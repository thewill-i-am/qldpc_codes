"""Convex worst-witness bundle step, with a quadratic Haar-infidelity constraint."""
from .model import np
from scipy import sparse
import clarabel

def quadratic(y,A):
    A=A.reshape(len(A),-1); return np.vdot(y,y).real,(A.conj()@y.ravel()).real,(A.conj()@A.T).real

def step(L,p,dL,dp,lo,hi,h0,h1,*,goal,penalty,meanweight,damping):
    k=len(dL); z=k+2; sc=1000.
    lm,lg,lh=quadratic(L/4,dL/4); pm,pg,ph=quadratic(p/np.sqrt(17),dp/np.sqrt(17)); sm,sg,sh=quadratic(h0,h1)
    P=np.zeros((z,z)); P[:k,:k]=sc*2*(lh*meanweight+sh+(damping/k)*np.eye(k)); P=sparse.csc_matrix(np.triu(P))
    q=np.r_[sc*2*(lg*meanweight+sg),1.,penalty]
    I=np.eye(z); As=[np.r_[-I[:k],I[:k],-I[-1:]]]; bs=[np.r_[-lo,hi,0]]; cones=[clarabel.NonnegativeConeT(2*k+1)]
    def bound(H,a,b0):
        # u=a.z+b0 >= sc x'Hx iff (1+u, 2*B*x, u-1) is in the Lorentz cone.
        e,v=np.linalg.eigh(.5*(H+H.T)); ok=e>max(1e-19,e[-1]*1e-13); B=np.sqrt(sc*e[ok])[:,None]*v[:,ok].T
        C=np.zeros((len(B)+2,z)); C[0]=C[-1]=-a; C[1:-1,:k]=-2*B; As.append(C); bs.append(np.r_[b0+1,np.zeros(len(B)),b0-1]); cones.append(clarabel.SecondOrderConeT(len(B)+2))
    bound(lh+ph,np.r_[-2*sc*(lg+pg),0,1],sc*(1-goal-lm-pm))
    def witness(v):
        f,g,H=quadratic(L@v,dL@v); bound(H,np.r_[-2*sc*g,1,0],-sc*f)
    e,v=np.linalg.eigh(L.conj().T@L)
    for i in np.where(e>=.72*e[-1])[0][-4:]: witness(v[:,i])
    opts=clarabel.DefaultSettings(); opts.verbose=False; opts.max_threads=1; opts.direct_solve_method='qdldl'; opts.max_iter=60
    opts.tol_gap_rel=opts.tol_gap_abs=2e-7; opts.tol_feas=1e-8
    xbest=np.zeros(k); fbest=e[-1]+meanweight*lm+sm+penalty*max(0.,lm+pm-(1-goal)); count=0; info='fallback'
    for i in range(8):
        solver=clarabel.DefaultSolver(P,q,sparse.csc_matrix(np.concatenate(As)),np.concatenate(bs),cones,opts); ans=solver.solve()
        info=str(ans.status)
        if ans.x is None or not np.isfinite(ans.x).all(): break
        x=np.clip(np.array(ans.x[:k]),lo,hi); t=ans.x[k]/sc; Y=L+(x@dL.reshape(k,-1)).reshape(L.shape); e,v=np.linalg.eigh(Y.conj().T@Y)
        mu=lm+2*lg@x+x@lh@x; inf=mu+pm+2*pg@x+x@ph@x
        f=e[-1]+meanweight*mu+sm+2*sg@x+x@sh@x+damping*(x@x)/k+penalty*max(0.,inf-(1-goal))
        if f<fbest: fbest=f; xbest=x.copy()
        count=i+1; info=str(ans.status); tol=max(1e-7,.005*e[-1]); bad=np.where(e>t+tol)[0]
        if not len(bad): break
        for j in bad[-2:]: witness(v[:,j])
    if np.linalg.norm(xbest)<1e-8:
        from .train import substep
        x,msg=substep(L,p,dL,dp,lo,hi,h0,h1,goal=goal,penalty=penalty,meanweight=meanweight,damping=damping)
        return x,f'{info}/{count} fallback: {msg}'
    return xbest,f'{info}/{count} bundle solves'
