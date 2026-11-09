"""First-cycle-trained Galerkin model retaining a quantum leakage memory.

Only the model Hilbert space is reduced. Full-H reference states are untouched.
No RWA, Pauli twirl, state normalization or absorbing-leakage boundary is used.
"""

from dataclasses import replace
import itertools
import time
from types import SimpleNamespace
import numpy as np
from scipy.linalg import eigh,qr,svd
from scipy.integrate import solve_ivp
from scipy.integrate import quad

from .hamiltonian import apply_local
from .stationary_propagation import StationaryPropagator
from .memory_dynamics import shifted_cycle


def training_basis(embedding,snapshots,rank):
    leakage=np.concatenate([W-embedding@(embedding.conj().T@W) for W in snapshots],axis=1)
    left,values,_=svd(leakage,full_matrices=False,check_finite=False)
    count=min(rank-embedding.shape[1],left.shape[1])
    if count<0:
        raise ValueError('Memory rank must retain the complete computational input space')
    Q,_=qr(np.column_stack([embedding,left[:,:count]]),mode='economic',check_finite=False)
    error=max(float(np.linalg.norm(W-Q@(Q.conj().T@W),2)) for W in snapshots)
    return Q,dict(rank=Q.shape[1],training_snapshot_operator_error=error,singular_values=values.tolist(),
        training_final_state_lower_bound=float(np.linalg.norm(snapshots[-1]-Q@(Q.conj().T@snapshots[-1]),2)),
        initial_embedding_error=float(np.linalg.norm(embedding-Q@(Q.conj().T@embedding),2)),
        qualification='Training uses first-cycle states only; later cycles are not used to construct the basis')


class CoherentMemoryModel:
    def __init__(self,system,basis,rtol=1e-10,atol=1e-12):
        self.system=system
        self.rtol=rtol
        self.atol=atol
        self.EJ=np.array([mode.EJ_GHz for mode in system.modes])
        self.n01=np.array([mode.charge[0,1] for mode in system.modes])
        self.f01=np.array([mode.energies[1] for mode in system.modes])
        H=basis.conj().T@(system.sparse_hamiltonian()@basis)
        values,Z=eigh((H+H.conj().T)/2,check_finite=False)
        self.energies=values
        self.basis=basis@Z
        Q=self.basis
        self.cosines=[Q.conj().T@apply_local(Q,mode.cosine,i,system.dimensions) for i,mode in enumerate(system.modes)]
        self.charges=[Q.conj().T@apply_local(Q,mode.charge,i,system.dimensions) for i,mode in enumerate(system.modes)]
        # The projected physical observables are Hermitian; remove only their
        # floating-point antisymmetric round-off before integration.
        self.cosines=[(A+A.conj().T)/2 for A in self.cosines]
        self.charges=[(A+A.conj().T)/2 for A in self.charges]
        self._prepare_operators()

    def _prepare_operators(self):
        self.cosine_means=[float(np.trace(A).real/len(A)) for A in self.cosines]
        self.charge_means=[float(np.trace(A).real/len(A)) for A in self.charges]
        self.centered_cosines=[A-value*np.eye(len(A)) for A,value in zip(self.cosines,self.cosine_means)]
        self.centered_charges=[A-value*np.eye(len(A)) for A,value in zip(self.charges,self.charge_means)]
        self.cache={}

    @classmethod
    def from_reduced_operators(cls,operators,rtol=1e-10,atol=1e-12):
        """Load a portable reduced model without constructing the full H.

        States returned by this instance use reduced coordinates. The provided
        input embedding also supplies the computational readout adjoint.
        """
        model=cls.__new__(cls)
        model.rtol=rtol
        model.atol=atol
        model.EJ=np.asarray(operators['EJ_GHz'])
        model.n01=np.asarray(operators['n01'])
        model.f01=np.asarray(operators['f01_GHz'])
        model.system=SimpleNamespace(nodes=len(model.EJ))
        model.energies=np.asarray(operators['idle_energies'])
        model.basis=np.eye(len(model.energies),dtype=complex)
        model.cosines=list(np.asarray(operators['cosine_operators']))
        model.charges=list(np.asarray(operators['charge_operators']))
        model.input_embedding=np.asarray(operators['input_coefficients'])
        model._prepare_operators()
        return model

    def evolve(self,base,embedding,cycles,output_angles,observer=None):
        origin=base.start_ns
        rank=self.basis.shape[1]
        inputs=embedding.shape[1]
        A=self.basis.conj().T@embedding
        offsets=np.zeros(self.system.nodes)
        rows=[]
        total_evaluations=0
        bits=np.array(list(itertools.product(range(2),repeat=self.system.nodes)))
        local=sum(bits[:,i]*self.f01[i] for i in range(self.system.nodes))
        for index in range(cycles):
            context=shifted_cycle(base,index,output_angles)
            frames={}
            for t,angles in context.frames:
                frames.setdefault(t,[]).append(np.asarray(angles))
            for low,high in zip(context.boundaries(),context.boundaries()[1:]):
                for angles in frames.get(low,[]):
                    offsets+=angles
                flux=StationaryPropagator.constant_flux(self,context,low,high)
                if flux is not None:
                    key=tuple(flux)
                    if key not in self.cache:
                        H=np.diag(self.energies).astype(complex)
                        for i,phi in enumerate(flux):
                            H+=self.EJ[i]*(1-np.cos(np.pi*phi))*self.cosines[i]
                        self.cache[key]=eigh((H+H.conj().T)/2,check_finite=False)
                    E,Q=self.cache[key]
                    physical=np.exp(-2j*np.pi*self.energies*(low-origin))[:,None]*A
                    physical=Q@(np.exp(-2j*np.pi*E*(high-low))[:,None]*(Q.conj().T@physical))
                    A=np.exp(2j*np.pi*self.energies*(high-origin))[:,None]*physical
                else:
                    active_flux=[p for p in context.flux if p.start_ns<high and p.start_ns+p.duration_ns>low]
                    active_drive=[p for p in context.microwave if p.start_ns<high and p.start_ns+p.duration_ns>low]
                    def rhs(t,flat):
                        a=flat.reshape(rank,inputs)
                        phase=np.exp(-2j*np.pi*self.energies*(t-origin))[:,None]
                        physical=phase*a
                        derivative=np.zeros_like(physical)
                        for p in active_flux:
                            phi=p.value(t)
                            coefficient=self.EJ[p.node]*(1-np.cos(np.pi*phi))
                            derivative+=coefficient*(self.centered_cosines[p.node]@physical)
                        for p in active_drive:
                            coefficient=p.value(t,offsets[p.node])/self.n01[p.node]
                            derivative+=coefficient*(self.centered_charges[p.node]@physical)
                        return (-2j*np.pi*phase.conj()*derivative).reshape(-1)
                    solution=solve_ivp(rhs,(low,high),A.reshape(-1),method='DOP853',rtol=self.rtol,atol=self.atol,max_step=.1,t_eval=[high])
                    if not solution.success:
                        raise RuntimeError(solution.message)
                    A=solution.y[:,-1].reshape(rank,inputs)
                    # Integrate the commuting scalar phase separately; this is
                    # an exact gauge decomposition, not RWA or state norm repair.
                    scalar=0.0
                    for p in active_flux:
                        integral=quad(lambda t:self.EJ[p.node]*(1-np.cos(np.pi*p.value(t))),low,high,epsabs=1e-12,epsrel=1e-12,limit=1000)[0]
                        scalar+=self.cosine_means[p.node]*integral
                    for p in active_drive:
                        integral=quad(lambda t:p.value(t,offsets[p.node])/self.n01[p.node],low,high,epsabs=1e-12,epsrel=1e-12,limit=1000)[0]
                        scalar+=self.charge_means[p.node]*integral
                    A*=np.exp(-2j*np.pi*scalar)
                    total_evaluations+=solution.nfev
                if observer:
                    observer(index+1,high,total_evaluations)
            for angles in frames.get(context.end_ns,[]):
                offsets+=angles
            reduced=np.exp(-2j*np.pi*self.energies*(context.end_ns-origin))[:,None]*A
            W=self.basis@reduced
            raw=embedding.conj().T@W
            M=np.exp(2j*np.pi*local*(context.end_ns-origin)-1j*(bits@offsets))[:,None]*raw
            rows.append(dict(cycle=index+1,states=W,map=M,offsets=offsets.copy(),
                isometry_defect=float(np.linalg.norm(W.conj().T@W-np.eye(inputs),2))))
        return rows,dict(rank=rank,rtol=self.rtol,atol=self.atol,rhs_evaluations=total_evaluations,
            policy='Full projected H; first-cycle-trained quantum memory retained continuously; commuting scalar phase integrated separately and restored; no state normalization')
