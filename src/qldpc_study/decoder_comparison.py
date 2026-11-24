"""Paired fixed-cohort decoder statistics with conservative family coverage."""

from scipy.stats import binomtest
from .e7_support import intervals


def paired_statistics(counts,family_size=52):
    n00,n01,n10,n11=map(int,counts); n=n00+n01+n10+n11
    assert n>0 and min(n00,n01,n10,n11)>=0
    positive=intervals(n01,n,alpha=.05/(2*family_size))['clopper_pearson']
    negative=intervals(n10,n,alpha=.05/(2*family_size))['clopper_pearson']
    low=positive[0]-negative[1]; high=positive[1]-negative[0]
    discordant=n01+n10
    return dict(shots=n,both_correct=n00,lsd_only_wrong=n01,osd_only_wrong=n10,both_wrong=n11,
        osd_failures=n10+n11,lsd_failures=n01+n11,osd_estimate=(n10+n11)/n,lsd_estimate=(n01+n11)/n,
        osd_Wilson95=intervals(n10+n11,n)['wilson'],lsd_Wilson95=intervals(n01+n11,n)['wilson'],
        paired_difference=(n01-n10)/n,simultaneous95_paired_difference=[low,high],
        interval_resolution='LSD_LOWER' if high<0 else 'LSD_HIGHER' if low>0 else 'UNRESOLVED',
        McNemar_exact_p=float(binomtest(n01,discordant,.5).pvalue) if discordant else 1.)


def holm_adjust(rows):
    adjusted=[None]*len(rows); previous=0.
    for rank,index in enumerate(sorted(range(len(rows)),key=lambda i:rows[i]['McNemar_exact_p'])):
        previous=max(previous,min(1.,(len(rows)-rank)*rows[index]['McNemar_exact_p']))
        adjusted[index]=previous
    return adjusted
