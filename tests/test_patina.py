import sys, unittest, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
import patina_rules as rules

class Look(unittest.TestCase):
    def test_maps(self):
        self.assertEqual(rules.resolve_library(root/'assets/look','portable')[1],'portable')
    def test_config(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(rules.options(d,[])['age'],1)
            for opts in [dict(age=-1),dict(age=float('nan')),dict(atlas=300),dict(seed=-1)]:
                with self.assertRaises(ValueError): rules.options(d,[],**opts)
    def test_parts(self):
        self.assertNotEqual(rules.choice('宿舍','勒脚'),rules.choice('宿舍','卷材压缝'))
    def test_seed(self):
        self.assertNotEqual(rules.seed_of('A',221),rules.seed_of('B',221))
