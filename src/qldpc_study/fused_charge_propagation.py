"""Algebraically equivalent Yoshida split in persistent charge coordinates.

Fuse adjacent local factors, keep all charge-basis amplitudes, and use small
skew-Hermitian exponentials. No Hilbert-space truncation or norm repair is added.
"""

import numpy as np
from scipy.linalg import expm

from .hamiltonian import apply_local
from .validated_propagation import StableSplit


class FusedChargeSplit(StableSplit):
    def __init__(self,system):
        super().__init__(system)
        self.gates={}
        self.idle_matrices=[]
        for mode,(_,Q) in zip(system.modes,self.charge_bases):
            self.idle_matrices.append(Q.T@np.diag(mode.energies)@Q)

    def local_gates(self,t,dt,context,offsets):
        flux=np.zeros(self.system.nodes)
        drive=np.zeros(self.system.nodes)
        for pulse in context.flux:
            flux[pulse.node]+=pulse.value(t)
        for pulse in context.microwave:
            drive[pulse.node]+=pulse.value(t,offsets[pulse.node])/self.system.modes[pulse.node].charge[0,1]
        gates=[]
        for i,mode in enumerate(self.system.modes):
            key=(i,float(flux[i]),float(dt)) if drive[i]==0 else None
            gate=self.gates.get(key) if key is not None else None
            if gate is None:
                # Extract exactly the same flux-dependent matrix change as the
                # frozen Mode.matrix implementation, then transform coordinates.
                Q=self.charge_bases[i][1]
                if flux[i]==0:
                    H=self.idle_matrices[i].copy()
                else:
                    H=Q.T@mode.matrix(flux[i],0)@Q
                H+=drive[i]*np.diag(self.charge_bases[i][0])
                H=(H+H.T)/2
                gate=expm(-2j*np.pi*dt*H)
                if key is not None:
                    self.gates[key]=gate
                    if len(self.gates)>512:
                        self.gates.pop(next(iter(self.gates)))
            gates.append(gate)
        return gates

    def apply_gates(self,W,gates):
        for i,gate in enumerate(gates):
            W=apply_local(W,gate,i,self.system.dimensions)
        return W

    def evolve(self,context,dt_ns,embedding=None,target=None,sample_interval_ns=1e9,**unused):
        if dt_ns<=0:
            raise ValueError('Positive time step required')
        V=self.system.computational_embedding()['embedding'] if embedding is None else embedding
        W=np.array(V,complex,copy=True)
        for i,(_,Q) in enumerate(self.charge_bases):
            W=apply_local(W,Q.T,i,self.system.dimensions)
        a=1/(2-2**(1/3))
        b=1-2*a
        offsets=np.zeros(self.system.nodes)
        frames={}
        for t,angles in context.frames:
            frames.setdefault(t,[]).append(np.asarray(angles))
        steps=0
        pending=None
        for low,high in zip(context.boundaries(),context.boundaries()[1:]):
            if pending is not None:
                W=self.apply_gates(W,pending)
                pending=None
            for angles in frames.get(low,[]):
                offsets+=angles
            count=max(1,int(np.ceil((high-low)/dt_ns)))
            dt=(high-low)/count
            phases=[np.exp(-2j*np.pi*dt*c*self.interaction_values) for c in (a,b,a)]
            for index in range(count):
                t=low+index*dt
                A=self.local_gates(t+a*dt/2,a*dt/2,context,offsets)
                B=self.local_gates(t+dt/2,b*dt/2,context,offsets)
                C=self.local_gates(t+(1-a/2)*dt,a*dt/2,context,offsets)
                first=A if pending is None else [x@y for x,y in zip(A,pending)]
                W=self.apply_gates(W,first)
                W*=phases[0]
                W=self.apply_gates(W,[x@y for x,y in zip(B,A)])
                W*=phases[1]
                W=self.apply_gates(W,[x@y for x,y in zip(C,B)])
                W*=phases[2]
                pending=C
                steps+=1
        if pending is not None:
            W=self.apply_gates(W,pending)
        for i,(_,Q) in enumerate(self.charge_bases):
            W=apply_local(W,Q,i,self.system.dimensions)
        return dict(final_states=W,steps=steps,trace=[],
            propagated_isometry_defect=float(np.linalg.norm(W.conj().T@W-V.conj().T@V,2)),
            scope='Complete retained charge-basis state; identical fourth-order factor sequence, adjacent local factors fused; no state repair')
