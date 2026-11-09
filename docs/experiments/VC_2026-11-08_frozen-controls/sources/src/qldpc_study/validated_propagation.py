"""Separate E5 numerical variant with divide-and-conquer local eigensolvers.

No state projection, norm repair, Hamiltonian modification or old-kernel edit.
The purpose is to diagnose repeated nonorthogonal eigenbasis transforms.
"""

import numpy as np
from scipy.linalg import eigh

from .hamiltonian import apply_local
from .pulse_calibration import CachedPropagator


class StableSplit(CachedPropagator):
    def __init__(self,system):
        super().__init__(system)
        self.charge_bases=[eigh(mode.charge,driver='evd',check_finite=False) for mode in system.modes]
        interaction=np.zeros(system.dimensions)
        for i in range(system.nodes):
            for j in range(i):
                a=self.charge_bases[i][0].reshape(tuple(system.levels if k==i else 1 for k in range(system.nodes)))
                b=self.charge_bases[j][0].reshape(tuple(system.levels if k==j else 1 for k in range(system.nodes)))
                interaction+=system.couplings_GHz[i,j]*a*b
        self.interaction_values=interaction.reshape(-1,1)

    def interaction(self,states,dt):
        if not np.any(self.system.couplings_GHz):
            return states
        if dt not in self.phase_cache:
            self.phase_cache[dt]=np.exp(-2j*np.pi*dt*self.interaction_values)
        for i,(_,Q) in enumerate(self.charge_bases):
            states=apply_local(states,Q.T,i,self.system.dimensions)
        states*=self.phase_cache[dt]
        for i,(_,Q) in enumerate(self.charge_bases):
            states=apply_local(states,Q,i,self.system.dimensions)
        return states

    def local(self,states,t,dt,context):
        system=self.system
        flux=np.zeros(system.nodes)
        drive=np.zeros(system.nodes)
        for pulse in context.flux:
            flux[pulse.node]+=pulse.value(t)
        for pulse in context.microwave:
            drive[pulse.node]+=pulse.value(t,self.frame_offsets[pulse.node])/system.modes[pulse.node].charge[0,1]
        for i,mode in enumerate(system.modes):
            if flux[i]==0 and drive[i]==0:
                phase=np.exp(-2j*np.pi*dt*mode.energies).reshape(tuple(system.levels if k==i else 1 for k in range(system.nodes))+(1,))
                states=(states.reshape((*system.dimensions,states.shape[1]))*phase).reshape(states.shape)
            else:
                key=(i,float(flux[i]),float(dt)) if drive[i]==0 else None
                gate=self.local_cache.get(key) if key is not None else None
                if gate is None:
                    E,Q=eigh(mode.matrix(flux[i],drive[i]),driver='evd',check_finite=False)
                    gate=(Q*np.exp(-2j*np.pi*dt*E))@Q.T
                    if key is not None:
                        self.local_cache[key]=gate
                        if len(self.local_cache)>256:
                            self.local_cache.popitem(last=False)
                states=apply_local(states,gate,i,system.dimensions)
        return states
