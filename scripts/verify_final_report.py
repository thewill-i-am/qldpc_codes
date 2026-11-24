"""Verify report products against authoritative compact evidence, without raw arrays."""

import argparse
import csv
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from qldpc_study.final_evidence import ROOT, claim_ledger, load, sha, source_paths, summary, tokens


def audit_counts(metrics):
    """Recompute inferential quantities from compact counts, independently of E8 code."""
    import numpy as np
    from scipy.stats import beta, binom, norm
    def key(r): return (r['basis'],r['bridge'],r['leaked_one'],r['arm'])
    primary={key(r):r for r in metrics['nominal_MC_rows']}
    assert len(primary)==52
    z=norm.ppf(.975)
    for r in primary.values():
        n=r['shots']; k=r['failures']; p=k/n
        assert sum(x['shots'] for x in r['repeats'])==n
        assert sum(x['failures'] for x in r['repeats'])==k
        assert r['failures_with_leakage']+r['failures_without_leakage']==k
        assert p==r['estimate'] and r['discarded_shots']==0
        center=(p+z*z/(2*n))/(1+z*z/n)
        half=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
        np.testing.assert_allclose(r['Wilson95'],[center-half,center+half],rtol=0,atol=2e-15)
    raw_p=[]
    for r in metrics['paired_rows']:
        n00,n01,n10,n11=r['counts']; n=r['shots']; assert sum(r['counts'])==n
        assert n10+n11==r['osd_failures']==primary[key(r)]['failures']
        assert n01+n11==r['lsd_failures']
        assert r['paired_difference']==(n01-n10)/n
        tail=.05/(4*len(primary))
        def bounds(k):
            return (0. if k==0 else beta.ppf(tail,k,n-k+1),1. if k==n else beta.ppf(1-tail,k+1,n-k))
        lo1,hi1=bounds(n01); lo2,hi2=bounds(n10)
        np.testing.assert_allclose(r['simultaneous95_paired_difference'],[lo1-hi2,hi1-lo2],rtol=0,atol=2e-15)
        p=min(1.,2*binom.cdf(min(n01,n10),n01+n10,.5)) if n01+n10 else 1.
        assert abs(p-r['McNemar_exact_p'])<2e-12; raw_p.append(p)
    previous=0.
    for rank,index in enumerate(sorted(range(len(raw_p)),key=raw_p.__getitem__)):
        previous=max(previous,min(1.,(len(raw_p)-rank)*raw_p[index]))
        assert abs(previous-metrics['paired_rows'][index]['McNemar_Holm_p'])<2e-12
    return dict(primary_count_rows=len(primary),paired_count_rows=len(raw_p),records=sum(r['shots'] for r in primary.values()))


def check_links(folder,published=None):
    published=published or folder; count=0
    for page in folder.glob('*'):
        if page.suffix not in ('.md','.html'): continue
        text=page.read_text()
        assert '{{' not in text, f'Unrendered template: {page}'
        links=re.findall(r'!?\[[^]]*\]\(([^)]+)\)',text) if page.suffix=='.md' else re.findall(r'(?:href|src)="([^"]+)"',text)
        for link in links:
            url=urlsplit(link)
            if url.scheme or not url.path: continue
            relative=Path(unquote(url.path)); destination=(published/relative).resolve()
            local=(folder/relative).resolve()
            assert local.exists() or destination.exists(),f'Broken local link: {page.name}: {link}'
            count+=1
    return count


def verify(output):
    from build_final_report import inventory, render
    config=load(ROOT/'configs/e9_final_report.json'); paths=source_paths(config)
    manifest=load(output/'EXPORT_MANIFEST.json')
    actual={p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file() and p.name!='EXPORT_MANIFEST.json'}
    assert actual==set(manifest['files']),'Manifest coverage mismatch'
    for name,digest in manifest['files'].items(): assert sha(output/name)==digest, 'Output hash mismatch: '+name
    expected=summary(config,paths); assert load(output/'metrics.json')==expected
    counts=audit_counts(expected)
    assert load(output/'SOURCE_INVENTORY.json')==inventory(config,paths),'Input/source seal mismatch'
    assert load(output/'spacing_assessment.json')==expected['spacing']
    assert expected['spacing']['safe_spacing_um'] is None and expected['spacing']['distance_factor_two_threshold_um'] is None
    import os
    values=tokens(expected); values['repo']=os.path.relpath(ROOT,output)
    for name in ('REPORT','PRESENTATION','SPACING_ASSESSMENT','REPRODUCIBILITY'):
        assert (output/(name+'.md')).read_text()==render((ROOT/config['output']/'templates'/(name+'.md')).read_text(),values)
    with (output/'claim_ledger.csv').open(newline='') as file: assert list(csv.DictReader(file))==claim_ledger(config)
    for claim in claim_ledger(config):
        value=load(ROOT/claim['evidence'])
        for token in claim['field'].strip('/').split('/'):
            value=value[int(token)] if isinstance(value,list) else value[token]
    for name,rows in [('coupling_grid',expected['coupling_grid']),('nominal_rates',expected['nominal_MC_rows']),('paired_counts',expected['paired_rows'])]:
        canonical=[{k:json.dumps(v,sort_keys=True) if isinstance(v,(list,dict)) else '' if v is None else str(v) for k,v in r.items()} for r in rows]
        with (output/(name+'.csv')).open(newline='') as file: assert list(csv.DictReader(file))==canonical
    assert len(re.findall(rb'/Type\s*/Page\b',(output/'PRESENTATION.pdf').read_bytes()))==12
    from PIL import Image
    for image in (output/'figures').glob('*.png'):
        with Image.open(image) as f: f.verify()
    return dict(status='PASS_REPORT_TRACEABILITY_ONLY',sealed_outputs=len(actual),sources=len(paths),local_links=check_links(output),slides=12,count_audit=counts,spacing='NOT_ESTABLISHED',new_physics=False,new_sampling=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--output',type=Path); args=parser.parse_args()
    config=load(ROOT/'configs/e9_final_report.json'); output=(args.output or ROOT/config['output']).resolve()
    print(json.dumps(verify(output),indent=2))


if __name__=='__main__': main()
