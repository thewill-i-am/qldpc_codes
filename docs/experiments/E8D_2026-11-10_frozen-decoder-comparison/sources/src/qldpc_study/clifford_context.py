"""Exact success-branch event response in a Clifford/Pauli-noise circuit.

Measurements are deferred onto fresh record wires; resets swap in fresh |0>.
No sampled trajectories, decoder tuning or postselection normalization is used.
"""

from dataclasses import dataclass
import itertools
import numpy as np
import stim
from .channel_screen import product


@dataclass
class Noise:
    name:str
    targets:list
    probabilities:list


def attenuation(P,noise):
    name=noise.name
    p=noise.probabilities
    value=1.0
    if name in ('X_ERROR','Y_ERROR','Z_ERROR','DEPOLARIZE1','PAULI_CHANNEL_1'):
        axis={'X_ERROR':1,'Y_ERROR':2,'Z_ERROR':3}.get(name)
        for q in noise.targets:
            a=P[q]
            if name=='DEPOLARIZE1':
                value*=1-4*p[0]/3 if a else 1
            elif name=='PAULI_CHANNEL_1':
                value*=1-2*sum(p[b-1] for b in (1,2,3) if a and b!=a)
            elif a and a!=axis:
                value*=1-2*p[0]
    elif name=='DEPOLARIZE2':
        for a,b in zip(noise.targets[::2],noise.targets[1::2]):
            if P[a] or P[b]:
                value*=1-16*p[0]/15
    else:
        raise ValueError('Unsupported noise: '+name)
    return value


def pullback(P,operations):
    weight=1.0
    for operation in reversed(operations):
        if isinstance(operation,Noise):
            weight*=attenuation(P,operation)
        else:
            P=P.before(operation)
    return P,weight


class CliffordContext:
    def __init__(self,circuit,support=(8,4,9,5),insertion_pairs=((8,4),(9,5))):
        self.support=tuple(support)
        self.operations=[]
        self.records=[]
        self.detectors=[]
        self.logicals={}
        self.next_wire=circuit.num_qubits
        self.cut=None
        def unitary(name,targets):
            if not self.operations or isinstance(self.operations[-1],Noise):
                self.operations.append(stim.Circuit())
            self.operations[-1].append(name,targets)
        def fresh():
            q=self.next_wire
            self.next_wire+=1
            return q
        for instruction in circuit.flattened():
            name=instruction.name
            targets=instruction.targets_copy()
            args=instruction.gate_args_copy()
            if name in ('TICK','QUBIT_COORDS','SHIFT_COORDS'):
                continue
            if name in ('DETECTOR','OBSERVABLE_INCLUDE'):
                indices=[self.records[len(self.records)+t.value] for t in targets]
                if name=='DETECTOR':
                    self.detectors.append(indices)
                else:
                    self.logicals.setdefault(int(args[0]),[]).extend(indices)
                continue
            qubits=[t.value for t in targets]
            if name=='CX' and self.cut is None:
                pairs=list(zip(qubits[::2],qubits[1::2]))
                if all(pair in pairs for pair in insertion_pairs):
                    # Prevent grouping a suffix gate into the prefix chunk.
                    self.cut=len(self.operations)
                    self.operations.append(stim.Circuit())
            if name in ('R','RX','RY'):
                for q in qubits:
                    unitary('SWAP',[q,fresh()])
                    if name!='R':
                        unitary('H',[q])
                    if name=='RY':
                        unitary('S',[q])
            elif name in ('M','MX','MY'):
                for target in targets:
                    q=target.value
                    record=fresh()
                    if name=='MY':
                        unitary('S_DAG',[q])
                    if name!='M':
                        unitary('H',[q])
                    unitary('CX',[q,record])
                    if name!='M':
                        unitary('H',[q])
                    if name=='MY':
                        unitary('S',[q])
                    if target.is_inverted_result_target:
                        unitary('X',[record])
                    self.records.append(record)
                    if args and args[0]:
                        self.operations.append(Noise('X_ERROR',[record],[args[0]]))
            elif name in ('X_ERROR','Y_ERROR','Z_ERROR','DEPOLARIZE1','DEPOLARIZE2','PAULI_CHANNEL_1'):
                self.operations.append(Noise(name,qubits,args))
            elif name in ('H','S','S_DAG','X','Y','Z','CX','CZ','SWAP','I'):
                unitary(name,qubits)
            else:
                raise ValueError('Unsupported circuit instruction: '+name)
        if self.cut is None:
            raise ValueError('Declared motif insertion pair batch not found')
        self.prefix=self.operations[:self.cut]
        self.suffix=self.operations[self.cut:]
        self.matrices=[np.eye(2),np.array([[0,1],[1,0]]),np.array([[0,-1j],[1j,0]]),np.diag([1,-1])]
        self.labels=list(itertools.product(range(4),repeat=len(self.support)))
        self.paulis=[product([self.matrices[a] for a in label]) for label in self.labels]
        self.pauli_array=np.array(self.paulis)
        self.responses={}
        self.response_labels={}

    def response(self,record_wires):
        key=tuple(sorted(q for q in set(record_wires) if record_wires.count(q)%2))
        if key in self.responses:
            return self.responses[key]
        P=stim.PauliString(self.next_wire)
        for q in key:
            P[q]=3
        P,suffix_weight=pullback(P,self.suffix)
        local=product([self.matrices[P[q]] for q in self.support])
        environment=P.copy()
        for q in self.support:
            environment[q]=0
        coefficients=[]
        for label in self.labels:
            term=environment.copy()
            for q,a in zip(self.support,label):
                term[q]=a
            pulled,weight=pullback(term,self.prefix)
            expected=0.0 if any(pulled[q] in (1,2) for q in range(self.next_wire)) else float(pulled.sign.real)
            coefficients.append(suffix_weight*weight*expected)
        result=(local,np.array(coefficients))
        self.responses[key]=result
        self.response_labels[key]=tuple(P[q] for q in self.support)
        return result

    def expectation(self,error_map,record_wires):
        local,response=self.response(record_wires)
        A=error_map.conj().T@local@error_map
        coefficients=np.einsum('aij,ji->a',self.pauli_array,A).real/len(A)
        return float(coefficients@response)

    def events(self,error_map,detector_count=8):
        return self.events_with_response(lambda wires:self.expectation(error_map,wires),detector_count)

    def expectation_pauli(self,weights,record_wires):
        key=tuple(sorted(q for q in set(record_wires) if record_wires.count(q)%2))
        _,response=self.response(record_wires)
        label=self.response_labels[key]
        index=self.labels.index(label)
        multiplier=self.pauli_multiplier(weights,record_wires)
        return float(multiplier*response[index])

    def pauli_multiplier(self,weights,record_wires):
        key=tuple(sorted(q for q in set(record_wires) if record_wires.count(q)%2))
        self.response(record_wires)
        label=self.response_labels[key]
        multiplier=0.0
        for row in weights:
            other=tuple('IXYZ'.index(a) for a in row['label'])
            sign=(-1)**sum(a!=b and a!=0 and b!=0 for a,b in zip(label,other))
            multiplier+=sign*row['weight']
        return float(multiplier)

    def events_with_response(self,expectation,detector_count=8):
        success=expectation([])
        detectors=self.detectors[:detector_count]
        singles=[expectation(wires) for wires in detectors]
        rows=[dict(event='erasure_flag',probability=1-success),dict(event='computational_return',probability=success)]
        for i,value in enumerate(singles):
            rows.append(dict(event=f'D{i}_and_return',probability=(success-value)/2))
        for i in range(len(detectors)):
            for j in range(i):
                joint=expectation(detectors[i]+detectors[j])
                rows.append(dict(event=f'D{j}_D{i}_and_return',probability=(success-singles[i]-singles[j]+joint)/4))
        logicals=[self.logicals[k] for k in sorted(self.logicals)[:2]]
        values=[expectation(wires) for wires in logicals]
        for i,value in enumerate(values):
            rows.append(dict(event=f'L{i}_and_return',probability=(success-value)/2))
        if len(logicals)==2:
            joint=expectation(logicals[0]+logicals[1])
            rows.append(dict(event='L0_or_L1_and_return',probability=(3*success-values[0]-values[1]-joint)/4))
        return rows
