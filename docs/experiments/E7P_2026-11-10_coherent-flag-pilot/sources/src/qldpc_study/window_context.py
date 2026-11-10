"""Exact flagged-sector continuation at the frozen BB8 measurement/reset positions."""

import itertools
import numpy as np
import stim
from .clifford_context import Noise,pullback
from .window_interface import FLAGS,PAULIS,tensor

SUPPORT=(8,4,9,5)


class SectorContext:
    def __init__(self,circuit,flags,bridge='dark',leaked_one=.5):
        self.flags=tuple(flags)
        self.live=[i for i,f in enumerate(flags) if not f]
        leaked=set()
        self.operations=[]; self.records=[]; self.detectors=[]; self.logicals={}
        self.next_wire=circuit.num_qubits
        self.boundary_log=[]
        self.cut=None; self.window_end=None
        after_reset=False
        def fresh():
            q=self.next_wire; self.next_wire+=1
            return q
        def unitary(name,targets):
            if not self.operations or isinstance(self.operations[-1],Noise):
                self.operations.append(stim.Circuit())
            self.operations[-1].append(name,targets)
        for instruction_index,instruction in enumerate(circuit.flattened()):
            name=instruction.name; args=instruction.gate_args_copy(); targets=instruction.targets_copy()
            if name in ('TICK','QUBIT_COORDS','SHIFT_COORDS'):
                continue
            if name in ('DETECTOR','OBSERVABLE_INCLUDE'):
                indices=[self.records[len(self.records)+t.value] for t in targets]
                if name=='DETECTOR': self.detectors.append(indices)
                else: self.logicals.setdefault(int(args[0]),[]).extend(indices)
                continue
            qubits=[t.value for t in targets]
            if name=='CX' and self.cut is None:
                pairs=list(zip(qubits[::2],qubits[1::2]))
                assert (8,4) in pairs and (9,5) in pairs
                self.cut=len(self.operations); self.operations.append(stim.Circuit())
                leaked={q for q,f in zip(SUPPORT,flags) if f}
                qubits=[q for pair in pairs if pair not in ((8,4),(9,5)) for q in pair]
            elif name=='CX' and after_reset and self.window_end is None:
                self.window_end=len(self.operations); self.operations.append(stim.Circuit())
            if name in ('R','RX','RY'):
                if self.cut is not None and len(self.records)>=8:
                    after_reset=True
                for q in qubits:
                    self.boundary_log.append(dict(instruction=instruction_index,operation=name,qubit=q,was_leaked=q in leaked,records_before=len(self.records)))
                    leaked.discard(q)
                    unitary('SWAP',[q,fresh()])
                    if name!='R': unitary('H',[q])
                    if name=='RY': unitary('S',[q])
            elif name in ('M','MX','MY'):
                for target in targets:
                    q=target.value
                    self.boundary_log.append(dict(instruction=instruction_index,operation=name,qubit=q,was_leaked=q in leaked,record_index=len(self.records)))
                    measurement_name=name
                    if q in leaked:
                        q=fresh(); measurement_name='M'
                        if leaked_one==.5: unitary('H',[q])
                        elif leaked_one==1: unitary('X',[q])
                        else: assert leaked_one==0
                    record=fresh()
                    if measurement_name=='MY': unitary('S_DAG',[q])
                    if measurement_name!='M': unitary('H',[q])
                    unitary('CX',[q,record])
                    if measurement_name!='M': unitary('H',[q])
                    if measurement_name=='MY': unitary('S',[q])
                    if target.is_inverted_result_target: unitary('X',[record])
                    self.records.append(record)
                    if args and args[0]: self.operations.append(Noise('X_ERROR',[record],[args[0]]))
            elif name=='CX':
                for a,b in zip(qubits[::2],qubits[1::2]):
                    if a in leaked or b in leaked:
                        if bridge=='randomize' and (a in leaked)!=(b in leaked):
                            self.operations.append(Noise('DEPOLARIZE1',[b if a in leaked else a],[.75]))
                        else: assert bridge in ('dark','randomize')
                    else: unitary('CX',[a,b])
            elif name=='DEPOLARIZE2':
                live=[]; single=[]
                for a,b in zip(qubits[::2],qubits[1::2]):
                    if a not in leaked and b not in leaked: live.extend((a,b))
                    elif (a in leaked)!=(b in leaked): single.append(b if a in leaked else a)
                if live: self.operations.append(Noise(name,live,args))
                if single: self.operations.append(Noise('DEPOLARIZE1',single,[4*args[0]/5]))
            elif name in ('X_ERROR','Y_ERROR','Z_ERROR','DEPOLARIZE1','PAULI_CHANNEL_1'):
                active=[q for q in qubits if q not in leaked]
                if active: self.operations.append(Noise(name,active,args))
            elif name in ('H','S','S_DAG','X','Y','Z','I'):
                active=[q for q in qubits if q not in leaked]
                if active: unitary(name,active)
            else:
                raise ValueError('Unsupported frozen instruction '+name)
        assert self.cut is not None and self.window_end is not None
        self.prefix=self.operations[:self.cut]
        self.suffix=self.operations[self.cut:]
        self.window=self.operations[self.cut:self.window_end]
        self.cache={}

    def response(self,records=(),data=(),window=False):
        key=(tuple(sorted(q for q in set(records) if records.count(q)%2)),tuple(data),window)
        if key in self.cache: return self.cache[key]
        P=stim.PauliString(self.next_wire)
        for q in key[0]: P[q]=3
        for q,a in data: P[q]=a
        P,weight=pullback(P,self.window if window else self.suffix)
        label=tuple(P[SUPPORT[i]] for i in self.live)
        for i,f in enumerate(self.flags):
            if f: assert P[SUPPORT[i]]==0,'A leaked register was used before its actual reset'
        environment=P.copy()
        for q in SUPPORT: environment[q]=0
        before,prefix_weight=pullback(environment,self.prefix)
        expected=0. if any(before[q] in (1,2) for q in range(self.next_wire)) else float(before.sign.real)
        result=(sum(a*4**(len(label)-1-i) for i,a in enumerate(label)),float(weight*prefix_weight*expected))
        self.cache[key]=result
        return result


def event_queries(context):
    events=[]
    for i,D in enumerate(context.detectors): events.append((f'D{i}',[D],[.5,-.5]))
    for i in range(len(context.detectors)):
        for j in range(i): events.append((f'D{j}_D{i}',[context.detectors[j],context.detectors[i],context.detectors[j]+context.detectors[i]],[.25,-.25,-.25,.25]))
    logical=[context.logicals[k] for k in sorted(context.logicals)[:2]]
    for i,L in enumerate(logical): events.append((f'L{i}',[L],[.5,-.5]))
    events.append(('L0_or_L1',[logical[0],logical[1],logical[0]+logical[1]],[.75,-.25,-.25,-.25]))
    for i in (0,1): events.append((f'M{i}',[[context.records[i]]],[.5,-.5]))
    events.append(('M0_M1',[[context.records[0]],[context.records[1]],[context.records[0],context.records[1]]],[.25,-.25,-.25,.25]))
    return events


def evaluate(contexts,sector_moments):
    mass=sum(m[0] for m in sector_moments)
    def expectation(records,data=(),window=False,required_flags=None):
        total=0.
        for flags,context,m in zip(FLAGS,contexts,sector_moments):
            if m[0]==0: continue
            if required_flags is not None and (flags[1],flags[3])!=required_flags: continue
            index,weight=context.response(tuple(records),tuple(data),window)
            total+=weight*m[index]
        return total
    rows=[]
    for name,queries,coefficients in event_queries(contexts[0]):
        probability=coefficients[0]*mass+sum(c*expectation(q) for c,q in zip(coefficients[1:],queries))
        rows.append(dict(event=name,probability=float(probability)))
    # Quantum data on the declared block-diagonal flag algebra at the actual
    # next-round reset/preparation boundary, conditioned on the first two records.
    cq=np.zeros((4,9,9),complex)
    first=contexts[0].records[:2]
    for data_flags in itertools.product((0,1),repeat=2):
        live=[i for i,f in enumerate(data_flags) if not f]
        idx=[]
        for bits in itertools.product(range(2),repeat=len(live)):
            iterator=iter(bits)
            idx.append(np.ravel_multi_index(tuple(2 if f else next(iterator) for f in data_flags),(3,3)))
        for label in itertools.product(range(4),repeat=len(live)):
            data=[((4,5)[i],a) for i,a in zip(live,label) if a]
            fourier=[]
            for a,b in itertools.product((0,1),repeat=2):
                fourier.append(expectation(([first[0]] if a else [])+([first[1]] if b else []),data,True,data_flags))
            matrix=tensor([PAULIS[a] for a in label])
            for c,(u,v) in enumerate(itertools.product((0,1),repeat=2)):
                coefficient=sum(((-1)**(a*u+b*v))*value for (a,b),value in zip(itertools.product((0,1),repeat=2),fourier))/(4*2**len(live))
                cq[c][np.ix_(idx,idx)]+=coefficient*matrix
    return rows,cq


def preparation(context):
    def value(label):
        P=stim.PauliString(context.next_wire)
        for q,a in label: P[q]=a
        before,weight=pullback(P,context.prefix)
        return 0. if any(before[q] in (1,2) for q in range(context.next_wire)) else float(weight*before.sign.real)
    local=[]
    for q in SUPPORT:
        rho=(np.eye(2)+sum(value([(q,a)])*PAULIS[a] for a in (1,2,3)))/2
        local.append(rho)
    error=0.
    for label in itertools.product(range(4),repeat=4):
        actual=value(list(zip(SUPPORT,label)))
        expected=np.prod([np.trace(rho@PAULIS[a]).real for rho,a in zip(local,label)])
        error=max(error,abs(actual-expected))
    assert error<1e-12
    return local,error
