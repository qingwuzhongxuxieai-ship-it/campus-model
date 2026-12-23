"""Offline checks for the input format and plan. No Blender or network required."""
from pathlib import Path
import csv
import json
import shutil
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import campus


class CampusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name) / '示例'
        shutil.copytree(ROOT / 'assets' / '奎文示例', self.project)

    def change(self, field, value, index=0):
        file = self.project / '建筑.csv'
        with file.open(encoding='utf-8-sig', newline='') as stream:
            records = list(csv.reader(stream))
        records[index + 1][records[0].index(field)] = value
        with file.open('w', encoding='utf-8-sig', newline='') as stream:
            csv.writer(stream).writerows(records)

    def test_fixture(self):
        data = campus.load(self.project)
        self.assertEqual([len(data[k]) for k in ('buildings','roads','zones','border')], [34,61,9,16])
        hall = next(b for b in data['buildings'] if b['id'] == 'B13')
        self.assertEqual((hall['name'], hall['levels'], hall['h']), ('报告厅','1',7.2))

    def test_plan(self):
        data = campus.load(self.project)
        data['title'] = 'A & B <校区>'
        file = self.project / 'plan.svg'
        campus.draw(data, file)
        root = ElementTree.parse(file).getroot()
        labels = [n.text for n in root.findall(".//{*}text[@class='id']")]
        self.assertCountEqual(labels, [b['id'] for b in data['buildings']])
        self.assertIn(data['title'], ''.join(root.itertext()))

    def test_rotated_footprint(self):
        x, y = zip(*campus.corners(dict(x=3, y=-5, w=10, d=4, angle=90)))
        self.assertAlmostEqual(max(x)-min(x), 4.0)
        self.assertAlmostEqual(max(y)-min(y), 10.0)
        self.assertAlmostEqual(sum(y)/4, -5.0)

    def test_duplicate_id(self):
        self.change('编号', 'B01', index=1)
        with self.assertRaisesRegex(ValueError, '唯一'):
            campus.load(self.project)

    def test_nonfinite_coordinate(self):
        self.change('东_m', 'nan')
        with self.assertRaisesRegex(ValueError, '有限'):
            campus.load(self.project)

    def test_negative_height(self):
        self.change('高_m', '-1')
        with self.assertRaisesRegex(ValueError, '必须为正'):
            campus.load(self.project)

    def test_missing_basis(self):
        self.change('高度依据', '')
        with self.assertRaisesRegex(ValueError, '高度依据'):
            campus.load(self.project)

    def test_zero_length_road(self):
        file = self.project / '场地.json'
        data = json.loads(file.read_text('utf-8-sig'))
        data['道路'] = [[0,0,0,0,6]]
        file.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '道路'):
            campus.load(self.project)


if __name__ == '__main__':
    unittest.main()
