"""Fast, read-only checks. No optimizer, campaign launcher or replay."""
from io import BytesIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import summarize as s
from summarize import e, np


class EvidenceTests(unittest.TestCase):
    def test_originals(self):
        baseline = e.originals()
        self.assertEqual(set(baseline),{(g,r) for g in e.PINS for r in e.ROLES})
        for g,v in zip(sorted(e.PINS), (.0180137449023,.0125405034833,.00933783574745,.00588604041750)):
            self.assertAlmostEqual(baseline[g,'reference'][0].worst_leakage_fraction,v,12)
            self.assertEqual(len({baseline[g,r][0] for r in e.ROLES}),3)

    def test_registered_refinement(self):
        # Global phase is irrelevant. A local phase can fail the map tolerance
        # even when the overlap and both leakages still meet every scalar gate.
        A = e.TARGET.astype(complex)
        def endpoint(M):
            return (M,e.Gate.read(e.map_metrics(M,e.TARGET)),2e-12)
        a,b = endpoint(A),endpoint(A*np.exp(.83j))
        self.assertTrue(e.refinement(80,'reference',a,b)['numerical_pass'])
        B = A.copy()
        B[2] *= np.exp(.0009j)
        b = endpoint(B)
        self.assertTrue(b[1].passed)
        ref = e.refinement(80,'basis',a,b)
        self.assertFalse(ref['numerical_pass'])
        self.assertFalse(ref['map_pass'])
        self.assertTrue(ref['worst_shift_pass'])

    def test_existing_physical_columns(self):
        d = e.OUT.parent/'d160-baseline-L5-dt025'
        if not (d/'endpoint.npz').is_file():
            self.skipTest('Ignored commissioning endpoint unavailable')
        r = e.load(d/'result.json')
        for name,digest in r['files'].items():
            e.checked(d/name,digest)
        frame = e.load(d/'controls.json')['frame']
        with np.load(d/'endpoint.npz',allow_pickle=False) as ep:
            small = e.extract(ep,5)
        buf = BytesIO()
        np.savez_compressed(buf,**small)
        self.assertLess(buf.tell(),65536)
        buf.seek(0)
        with np.load(buf,allow_pickle=False) as a:
            gate,iso,mean,worst = e.readback(a,r,frame)
        self.assertAlmostEqual(worst,.1120332426072,12)
        self.assertGreater(worst,max(r['outside_population_by_basis_input']))
        self.assertLess(iso,e.NUM['isometry_guard'])
        self.assertFalse(gate.passed)
        with self.assertRaisesRegex(ValueError,'singular'):
            e.readback({**small,'singular_values':np.ones(16)},r,frame)
        with self.assertRaisesRegex(ValueError,'target'):
            e.readback({**small,'target':np.eye(16)},r,frame)

    def test_vector_pdf(self):
        # Renderer-only unit test; send an identical before/after series to a
        # memory buffer. Never create a simulated holdout or publish test data.
        baseline = e.originals()
        rows = []
        for gap in sorted(e.PINS):
            gate = s.metrics(baseline[gap,'reference'][0])
            rows.append(dict(gap_um=gap,role='reference',original=gate,retuned=gate))
        buf = BytesIO()
        with TemporaryDirectory(dir=e.HERE) as cache:
            os.environ['MPLCONFIGDIR'] = cache
            s.chart(buf,dict(roles=rows,refinements=[dict(gap_um=80,numerical_pass=False)],
                      reference_scalar_pass_count=0,numerical_pass_count=7))
        self.assertTrue(buf.getvalue().startswith(b'%PDF-'))


if __name__=='__main__':
    unittest.main()
