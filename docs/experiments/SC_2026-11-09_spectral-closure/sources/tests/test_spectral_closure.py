import numpy as np
from qldpc_study.spectral_closure import occupied_modes


def test_occupation_selection_keeps_relevant_high_index_modes():
    eigenvectors=np.eye(8)
    state=np.zeros((8,1))
    state[0,0]=np.sqrt(.99)
    state[7,0]=.1
    selected,error=occupied_modes(eigenvectors,[state],1e-6)
    assert set(selected)=={0,7}
    assert error<1e-12


def test_occupation_selection_does_not_normalize_omitted_population():
    state=np.array([[np.sqrt(.99)],[.1]])
    selected,error=occupied_modes(np.eye(2),[state],.11)
    assert list(selected)==[0]
    assert abs(error-.1)<1e-12
