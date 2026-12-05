"""Single-core d80 endpoint multistarts. Run as a module from the worktree root.

    taskset -c 2 $PY -B -m experiments.leakage_retune.by_gap.d80.search explore
    taskset -c 2 $PY -B -m experiments.leakage_retune.by_gap.d80.search all TAG ...

TAG names existing d80_TAG runs; each new run requires a fresh directory.
"""
import argparse
import os
import resource
import time

assert os.sched_getaffinity(0) == {2}
resource.setrlimit(resource.RLIMIT_AS, (3 * 1024**3, 3 * 1024**3))
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'

from experiments.leakage_retune.screen.train import Run, Screen, RESULTS, ROOT, KEYS, load, write, metrics, loss
from experiments.leakage_retune.screen.joint import restart_seeds

EXP = ROOT / 'experiments/leakage_retune'


def folder(tag):
    assert tag and all(c.isalnum() or c == '_' for c in tag)
    return RESULTS / ('d80_' + tag)


def record(tag):
    name,sep,seed=tag.partition(':'); assert not sep or seed.isalnum()
    return folder(name)/((seed if sep else 'margin')+'.json')


class Search(Run):
    """Retain both the optimizer merit incumbent and the margin-feasible incumbent."""
    def simulate(self,w,label,direct=()):
        W,M,m = super().simulate(w,label,direct)
        value = loss(m,self.goal,self.penalty)
        rank = (max(0.,.9905-m[KEYS[0]]),m[KEYS[2]],m[KEYS[1]])
        if value < getattr(self,'value',float('inf')):
            self.value, self.w = value, w
        if rank < getattr(self,'mr',(float('inf'),)):
            self.mr = rank
            write(self.path/'margin.json',dict(gap_um=80,waveform=w,screen_metrics=m,trial=self.count,label=label))
        sr=(rank[0],rank[1]+rank[2],rank[1]);
        if sr < getattr(self,'sr',(float('inf'),)):
            self.sr=sr;write(self.path/'sum.json',dict(gap_um=80,waveform=w,screen_metrics=m,trial=self.count,label=label))
        return W,M,m


def local(m,tag,w,origin,orbit,it,family,radius,penalty,goal,seed):
    r=Search(m,folder(tag),1800,8000,goal,penalty)
    write(r.path/'plan.json',dict(origin=origin,orbit=orbit,iterations=it,family=family,radius=radius,seed=seed))
    if orbit:
        r.orbit(w,orbit,seed)
        w=r.w
    r.optimize(w,family,it,radius)
    r.trace.close()
    write(r.path/'summary.json',dict(evaluations=r.count,wall_seconds=time.monotonic()-r.t,
          peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
          best=r.best,margin=load(r.path/'margin.json')['screen_metrics']))


def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=['explore','all','fine'])
    p.add_argument('tags',nargs='*'); p.add_argument('--suffix',default='a'); p.add_argument('--iterations',type=int,default=10)
    p.add_argument('--orbit',type=int,default=0); p.add_argument('--penalty',type=float,default=10.)
    p.add_argument('--goal',type=float,default=.99075); p.add_argument('--radius',type=float,default=1.3)
    a=p.parse_args(); fine=a.mode=='fine'; m=Screen(80,6,256 if fine else 128,.25 if fine else .5,41 if fine else 25)
    if a.mode=='explore':
        names=['long','short','warm']; files=[EXP/'screen/pilots/gap80.json',EXP/'screen/pilots/gap80_short_screen.json',EXP/'flux_design/candidates/warm_start_80.json']
        seeds=[load(f)['waveform'] for f in files]; origins=[str(f.relative_to(ROOT)) for f in files]
        lib=folder('joint_short'); rest=restart_seeds(lib,number=14,min_overlap=.962)
        seeds+=rest; names += [f'joint{i}' for i in range(len(rest))]; origins += [str(lib.relative_to(ROOT))]*len(rest)
        for i,(tag,w,o) in enumerate(zip(names,seeds,origins)):
            local(m,tag,w,o,192,6,'core',1.8,12.,.9908,80401+i)
    else:
        for i,tag in enumerate(a.tags):
            src=record(tag); w=load(src)['waveform']; name=f"{tag.replace(':','_')}_{a.suffix}"
            if fine:
                r=Search(m,folder(name),180,2,a.goal,a.penalty); r.simulate(w,'fixed:'+str(src.relative_to(ROOT)));r.trace.close()
            else:
                local(m,name,w,str(src.relative_to(ROOT)),a.orbit,a.iterations,'all',a.radius,a.penalty,a.goal,81201+i)


if __name__=='__main__':
    main()
