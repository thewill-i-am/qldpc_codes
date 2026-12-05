"""Mix independently calibrated CNOT halves and their phase orbits, including leakage memory."""
from .search import folder, record, Search, Screen, RESULTS, load, write
from experiments.leakage_retune.screen.model import np, BITS, TARGET, KEYS, TAU
from experiments.leakage_retune.screen.train import phase_orbit, perturb
from experiments.leakage_retune.screen.joint import halves, restart_seeds
from scipy.stats import qmc
import argparse
import copy
import json
import resource
import time


def canonical(w,ref):
    """Gauge change only: physical pulse phases AND final row phases stay fixed."""
    w=copy.deepcopy(w); d=np.array([v for _,v in ref['frames']])-np.array([v for _,v in w['frames']]);
    for p in w['microwave']:
        p['phase_offset']+=sum(v[p['node']] for (t,_),v in zip(ref['frames'],d) if t<=p['start_ns'])
    w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']-d.sum(axis=0)).tolist(); w['frames']=copy.deepcopy(ref['frames']);return w


def mix(l,r,angles):
    w=copy.deepcopy(l);w['flux'][1]=r['flux'][1]; w['microwave'][4:]=r['microwave'][4:]
    w['output_calibration_angles_rad']=(np.array(l['output_calibration_angles_rad'][:2]+r['output_calibration_angles_rad'][2:])+angles).tolist();return w


def composite(w,index,delta):
    """Repartition two adjacent XY rotations with the same ideal SU(2) product.

    Detunings, leakage and spectator effects need not be invariant; all actual
    waveforms are scored on the four-island model. Axes use a common frame for
    the two adjacent drives. Quaternion convention exp(-i theta n.sigma/2).
    """
    p,q=w['microwave'][index:index+2]; pa,qa=[v['phase']+v['phase_offset'] for v in (p,q)]
    def quat(v,axis):
        t=v['angle']*v['scale']/2;return np.array([np.cos(t),np.sin(t)*np.cos(axis),np.sin(t)*np.sin(axis),0.])
    def mul(a,b):return np.r_[a[0]*b[0]-a[1:]@b[1:],a[0]*b[1:]+b[0]*a[1:]+np.cross(a[1:],b[1:])]
    U=mul(quat(q,qa),quat(p,pa))
    for h in range(8):
        a=pa+delta*.65**h;c,s=np.cos(a),np.sin(a); t=np.arctan2(U[3],U[1]*s-U[2]*c)%np.pi
        B=mul(U,np.array([np.cos(t),-np.sin(t)*c,-np.sin(t)*s,0.]))
        b=np.arctan2(B[2],B[1]);v=2*np.arctan2(np.linalg.norm(B[1:]),B[0]);sp=2*t/p['angle'];sq=v/q['angle']
        if .6<=sp<=1.4 and .6<=sq<=1.4:
            p['scale']=sp;q['scale']=sq;p['phase_offset']+=a-pa;q['phase_offset']+=np.angle(np.exp(1j*(b-qa)))
            assert min(np.linalg.norm(mul(quat(q,b),quat(p,a))-sg*U) for sg in (-1,1))<1.e-9;break


def run(a):
    m=Screen(80,6,128,.5,25); path=folder(a.tag); r=Search(m,path,2400,50000000,.99075,8.)
    seeds=[load(record(t))['waveform'] for t in a.sources]
    for t in a.sources:
        if ':' in t or a.flanks or not (folder(t)/'plan.json').is_file():continue
        with (folder(t)/'trials.jsonl').open() as f:
            row=min((json.loads(line) for line in f),key=lambda row:row['objective'],default=None)
        if row: seeds.append(row['waveform'])
    if a.library:seeds+=restart_seeds(folder(a.library),number=36,min_overlap=.973)
    orig=seeds[0];seeds=[canonical(w,m.ref) for w in seeds]
    assert np.max(abs(m.propagate(seeds[0])[1]-m.propagate(orig)[1]))<1e-10
    write(path/'plan.json',vars(a)); lib=[[],[]]; arr=[[],[]]
    for j in (0,1):
        seen=set(); z=qmc.Sobol(4,scramble=True,seed=81301+j+a.seed); phases=z.random_base2(12)
        for i,w in enumerate(seeds):
            p=w['flux'][j]; pulses=w['microwave'][4*j:4*j+4]; tag=(round(p['amplitude'],6),round(p['ramp_ns'],1),p.get('shape','sin2'),*(round(t[k],3) for t in pulses for k in ('scale','phase_offset','drag_ns','detuning_MHz')))
            if tag in seen:continue
            seen.add(tag)
            if a.flanks:
                # Go off the isolated-CZ return minima on BOTH sides. A trial can
                # win via cancellation across the idle even if either half alone leaks.
                T=p['hold_ns']+2*p['ramp_ns']; rr=p['ramp_ns']; fac=max(.95,min(rr/18,5.))
                rs=np.unique(np.clip(rr+fac*np.array([-6,-2,-1,-.42,0,.42,1,2,6]),.75,T*.498));
                co=[('flux',j,'amplitude',.0001),('flux',j,'ramp_ns',1.)]
                for da in (-6.,-2.,-1.2,-.6,-.2,0.,.2,.6,1.2,2.,6.):
                    for rx in rs:
                        ch,_=perturb(m,w,co,[da,rx-rr]);v=canonical(ch,m.ref)
                        lib[j].append(v);arr[j].append(halves(m,v,j))
                continue
            for ix in range(a.samples+1):
                v=w
                if ix:
                    x=np.zeros(4);bits=[0,0]; u=phases[(i*a.samples+ix)%4096]; x[j*2:j*2+2]=TAU*u[:2]; bits[j]=ix%2
                    if a.composite and ix%4: x[j*2:j*2+2]=(u[:2]-.5)*1.6;bits[j]=0
                    v=phase_orbit(w,x,bits)
                    if a.composite:
                        composite(v,4*j,2.4*(u[2]-.5));composite(v,4*j+2,2.4*(u[3]-.5))
                lib[j].append(v); arr[j].append(halves(m,v,j))
    F,B=map(np.array,arr); print('hybrid library',len(F),len(B),flush=True)
    write(path/'library.json',dict(left=lib[0],right=lib[1])); mt=[]; deltas=[]
    clock=TAU*orig['physical_duration_ns']*np.array(m.freq)-np.sum([v for _,v in m.ref['frames']],axis=0)
    left=np.array([v['output_calibration_angles_rad'][:2] for v in lib[0]])
    for k,G in enumerate(B):
        cal=np.broadcast_to(clock,(len(F),4)).copy();cal[:,:2]-=left;cal[:,2:]-=lib[1][k]['output_calibration_angles_rad'][2:]
        M=(G.conj().T@F)*np.exp(1j*cal@BITS.T)[:,:,None]; d=(M*TARGET).sum(axis=2); delta=np.zeros_like(cal)
        for _ in range(5):
            for h in range(4):
                sel=BITS[:,h].astype(bool); dz=np.angle(d[:,sel].sum(axis=1)*d[:,~sel].sum(axis=1).conj());delta[:,h]+=dz;d[:,sel]*=np.exp(-1j*dz)[:,None]
        fro=(abs(M)**2).sum(axis=(1,2)); overlap=(fro+abs(d.sum(axis=1))**2)/(16*17)
        mt.append(np.stack([overlap,1-fro/16,1-np.linalg.eigvalsh(M.conj().transpose(0,2,1)@M)[:,0]],axis=1));deltas.append(delta)
    mt=np.array(mt);deltas=np.array(deltas);np.savez_compressed(path/'scores.npz',metrics=mt,output_delta_rad=deltas)
    ol,mean,worst=mt.transpose(2,0,1); seen=[];r.count+=ol.size
    for penalty in (300.,2.,9.,.5):
        n=0
        for ix in np.argsort((worst+.15*mean+penalty*np.maximum(.99065-ol,0)).ravel()):
            j,i=np.unravel_index(ix,ol.shape); w=mix(lib[0][i],lib[1][j],deltas[j,i]);sig=np.array([f for p in w['flux'] for f in [p['amplitude']/.00012,p['ramp_ns']/3,10*(p.get('shape','sin2')=='quintic')]])
            if any(max(abs(sig-s))<1 for s in seen):continue
            seen.append(sig);_,_,v=r.simulate(w,f'replay:{i}:{j}'); assert max(abs(np.array([v[k] for k in KEYS])-mt[j,i]))<1.e-9
            write(path/f'seed{len(seen)-1}.json',dict(gap_um=80,waveform=w,screen_metrics=v,left=int(i),right=int(j),penalty=penalty));n+=1
            if n==4:break
    r.trace.close();write(path/'summary.json',dict(evaluations=r.count,pairs=ol.size,wall_seconds=time.monotonic()-r.t,best=r.best,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('tag');p.add_argument('sources',nargs='+');p.add_argument('--library');p.add_argument('--samples',type=int,default=16);p.add_argument('--seed',type=int,default=0);p.add_argument('--composite',action='store_true');p.add_argument('--flanks',action='store_true');run(p.parse_args())
