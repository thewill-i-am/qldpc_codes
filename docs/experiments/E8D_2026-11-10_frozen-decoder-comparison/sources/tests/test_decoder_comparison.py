from qldpc_study.decoder_comparison import paired_statistics,holm_adjust


def test_paired_difference_changes_sign_when_decoder_labels_are_swapped():
    a=paired_statistics([9400,50,150,400]); b=paired_statistics([9400,150,50,400])
    assert a['paired_difference']==-b['paired_difference']
    assert a['simultaneous95_paired_difference'][0]==-b['simultaneous95_paired_difference'][1]
    assert a['McNemar_exact_p']==b['McNemar_exact_p']
    assert a['interval_resolution']=='LSD_LOWER' and b['interval_resolution']=='LSD_HIGHER'


def test_zero_discordance_and_family_adjustment_do_not_claim_an_improvement():
    same=paired_statistics([900,0,0,100]); assert same['paired_difference']==0 and same['McNemar_exact_p']==1
    assert same['simultaneous95_paired_difference'][0]<=0<=same['simultaneous95_paired_difference'][1]
    values=holm_adjust([dict(McNemar_exact_p=p) for p in (.01,.04,.001)])
    assert values==[.02,.04,.003]
