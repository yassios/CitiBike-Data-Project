"""Small offline ZIP fixtures; no Fabric execution is claimed."""
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

NOTEBOOK = json.loads((Path(__file__).resolve().parents[1] / 'notebooks/02_prepare_trip_csvs.ipynb').read_text())
CODE = [''.join(c['source']) for c in NOTEBOOK['cells'] if c['cell_type'] == 'code']


def make_zip(members):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, content in members:
            archive.writestr(name, content)
    return stream.getvalue()


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ns = {}
        exec(CODE[0], self.ns)
        exec(CODE[1], self.ns)
        self.output = self.root / 'bronze'

    def landed(self, key, members):
        folder = self.root / 'raw/citibike/trips/objects' / key / 'version'
        folder.mkdir(parents=True)
        archive = folder / 'random-id.zip'
        archive.write_bytes(make_zip(members))
        (folder / 'receipt-id.json').write_text(json.dumps(dict(status='success',
            source=dict(key=key), artifact_name=archive.name, completed_at='2026-11-13')))
        return archive

    def run_notebook(self):
        ns = {}
        exec(CODE[0], ns)
        ns['lakehouse_files_root'] = str(self.root)
        with patch('builtins.print'):
            for cell in CODE[1:]:
                exec(cell, ns)
        return ns

    def test_schema_folders_original_bytes_metadata_and_rerun(self):
        original = b'\xef\xbb\xbftripduration,starttime\r\n12,"two\nlines"\r\n'
        self.landed('2013-citibike.zip', [('sub/annual.csv', original)])
        self.landed('2026.zip', [('ride.csv', 'ride_id,started_at\n1,today')])
        self.landed('JC-202601.zip', [('jc.csv', 'a\n1')])
        first = self.run_notebook()
        self.assertEqual((self.output / 'oldschema/annual.csv').read_bytes(), original)
        self.assertTrue((self.output / 'newschema/ride.csv').is_file())
        meta = json.loads((self.output / 'oldschema/_metadata.json').read_text())
        self.assertEqual(meta['files'][0]['columns'], ['tripduration', 'starttime'])
        self.assertEqual(meta['files'][0]['source_zip'], '2013-citibike.zip')
        self.assertFalse(list(self.output.rglob('jc.csv')))
        second = self.run_notebook()
        self.assertEqual(first['metadata'], second['metadata'])
        self.assertEqual(len(list(self.output.rglob('*.csv'))), 2)

    def test_nested_archive_and_ride_id_header_variants(self):
        self.landed('2023-citibike.zip', [
            ('part.zip', make_zip([('a.csv', 'RideID,type\n1,bike')])),
            ('folder/b.csv', 'Ride ID,type\n2,bike'),
            ('c.csv', 'RIDE_ID,type\n3,bike'),
            ('d.csv', 'bikeid,type\n4,bike'),
            ('__MACOSX/._fake.csv', 'ignored')])
        self.run_notebook()
        self.assertEqual(len(list((self.output / 'newschema').glob('*.csv'))), 3)
        self.assertEqual(len(list((self.output / 'oldschema').glob('*.csv'))), 1)

    def test_all_duplicate_files_retained_on_rerun(self):
        self.landed('2018.zip', [('one/part.csv', 'a\n1'),
                                ('two/part.csv', 'a\n1'),
                                ('three/part.csv', 'a\n2')])
        self.landed('201804.zip', [('part.csv', 'a\n1')])
        first = self.run_notebook()
        folder = self.output / 'oldschema'
        self.assertEqual(sorted(p.name for p in folder.glob('*.csv')),
                         ['part.csv', 'part__2.csv', 'part__3.csv', 'part__4.csv'])
        self.assertEqual(len(first['metadata']['oldschema']), 4)
        self.assertEqual(len([p for p in folder.glob('*.csv') if p.read_text() == 'a\n1']), 3)
        second = self.run_notebook()
        self.assertEqual(first['metadata'], second['metadata'])
        self.assertEqual(len(list(folder.glob('*.csv'))), 4)

    def test_same_name_in_different_schemas_keeps_original_filename(self):
        self.landed('year.zip', [('one/part.csv', 'starttime\nyesterday'),
                                 ('two/part.csv', 'ride_id\n123')])
        self.run_notebook()
        self.assertTrue((self.output / 'oldschema/part.csv').is_file())
        self.assertTrue((self.output / 'newschema/part.csv').is_file())

    def test_unsafe_path_fails(self):
        self.landed('202601.zip', [('../escape.csv', 'a\n1')])
        with self.assertRaisesRegex(ValueError, 'Unsafe ZIP'):
            self.run_notebook()
        self.assertFalse((self.root / 'escape.csv').exists())

    def test_corrupt_zip_fails(self):
        archive = self.landed('202601.zip', [('a.csv', 'a\n1')])
        archive.write_bytes(b'incomplete')
        with self.assertRaises(zipfile.BadZipFile):
            self.run_notebook()
        self.assertEqual(list(self.output.rglob('_metadata.json')), [])


if __name__ == '__main__':
    unittest.main()
