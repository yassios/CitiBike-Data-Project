"""Offline behavioral checks; no Fabric or real source execution is claimed."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse
import zipfile
from xml.sax.saxutils import escape

NOTEBOOK_PATH = Path(__file__).resolve().parents[1] / 'notebooks/01_ingest_trip_archives.ipynb'
NOTEBOOK = json.loads(NOTEBOOK_PATH.read_text())
CODE = [''.join(cell['source']) for cell in NOTEBOOK['cells'] if cell['cell_type'] == 'code']
HELPERS = CODE[1]


def zip_bytes():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('part1.csv', 'ride_id,started_at\n1,2026-01-01\n')
        archive.writestr('part2.csv', 'ride_id,started_at\n2,2026-01-02\n')
    return buffer.getvalue()


class Response(io.BytesIO):
    def __init__(self, payload, etag='"abc"'):
        super().__init__(payload)
        self.headers = {'ETag': etag}
        self.status = 200


def listing(key='2026 test.zip', size=1, token=None):
    encoded = escape(key)
    return (f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
            f'<IsTruncated>{str(token is not None).lower()}</IsTruncated>'
            f'<Contents><Key>{encoded}</Key><Size>{size}</Size><ETag>"abc"</ETag>'
            '<LastModified>2026-11-13T00:00:00Z</LastModified></Contents>'
            + (f'<NextContinuationToken>{token}</NextContinuationToken>' if token else '')
            + '</ListBucketResult>').encode()


class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.ns = {}
        exec(HELPERS, self.ns)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.payload = zip_bytes()
        self.record = {'key': 'nested/2026 test.zip', 'size': len(self.payload),
                       'etag': '"abc"', 'last_modified': '2026-11-13T00:00:00Z'}
        self.config = {'source_base_url': 'https://example.test/tripdata/',
                       'request_timeout_seconds': 1, 'max_attempts': 2,
                       'backoff_seconds': 0, 'chunk_bytes': 11,
                       'verify_zip_crc': True, 'verify_existing_sha256': True}

    def ingest(self, opener, record=None):
        return self.ns['ingest_archive'](record or self.record, self.root, self.config, opener)

    def test_pagination_encoding_and_filter(self):
        requests = []
        def opener(request, timeout):
            requests.append(request.full_url)
            self.assertNotIn('encoding-type', request.full_url)
            if len(requests) == 1:
                return Response(listing('one file.zip', token='next+/='))
            return Response(listing('index.html'))
        result = self.ns['discover_archives']('https://example.test/', 1, 2, 0, opener)
        self.assertEqual([x['key'] for x in result['archives']], ['one file.zip'])
        self.assertEqual(result['listing_pages'], 2)
        self.assertIn('continuation-token=next%2B%2F%3D', requests[1])

    def test_original_keys_preserve_spaces_plus_percent_and_xml_entities(self):
        for key in ('JC-201708 citibike-tripdata.csv.zip', 'literal+plus.zip',
                    'literal%20name.zip', 'a&b.zip'):
            with self.subTest(key=key):
                inventory = self.ns['discover_archives'](
                    'https://example.test/', 1, 2, 0,
                    lambda *a, **k: Response(listing(key, len(self.payload))))
                record = inventory['archives'][0]
                self.assertEqual(record['key'], key)
                urls = []
                def opener(request, timeout):
                    urls.append(request.full_url)
                    return Response(self.payload)
                result = self.ingest(opener, record)
                self.assertEqual(result['status'], 'downloaded')
                self.assertEqual(urls[0], self.config['source_base_url']
                                 + urllib.parse.quote(key, safe='/'))

    def test_repeated_pagination_token_fails(self):
        with self.assertRaisesRegex(ValueError, 'continuation token'):
            self.ns['discover_archives']('https://example.test/', 1, 2, 0,
                                       lambda *a, **k: Response(listing(token='same')))

    def test_download_readback_and_unchanged_rerun(self):
        requests = []
        def opener(request, timeout):
            requests.append(request)
            return Response(self.payload)
        first = self.ingest(opener)
        second = self.ingest(opener)
        self.assertEqual(first['status'], 'downloaded')
        self.assertEqual(second['status'], 'reused')
        self.assertEqual(len(requests), 1)
        self.assertIn('2026%20test.zip', requests[0].full_url)
        self.assertEqual(requests[0].get_header('If-match'), '"abc"')
        receipt = json.loads((self.root / first['receipt_path']).read_text())
        self.assertEqual(receipt['sha256'], hashlib.sha256(self.payload).hexdigest())
        self.assertEqual(len(receipt['zip_inventory']['csv_members']), 2)

    def test_incomplete_download_retries_without_success_receipt(self):
        count = 0
        def opener(*args, **kwargs):
            nonlocal count
            count += 1
            return Response(self.payload[:-8] if count == 1 else self.payload)
        self.assertEqual(self.ingest(opener)['status'], 'downloaded')
        self.assertEqual(count, 2)
        self.assertEqual(len([p for p in self.root.rglob('*.zip') if p.is_file()]), 1)
        self.assertEqual(len(list(self.root.rglob('receipt-*.json'))), 1)

    def test_corrupt_same_size_existing_file_is_downloaded_again(self):
        first = self.ingest(lambda *a, **k: Response(self.payload))
        (self.root / first['artifact_path']).write_bytes(b'x' * len(self.payload))
        second = self.ingest(lambda *a, **k: Response(self.payload))
        self.assertEqual(second['status'], 'downloaded')
        self.assertNotEqual(first['artifact_path'], second['artifact_path'])

    def test_revised_source_preserves_old_version(self):
        first = self.ingest(lambda *a, **k: Response(self.payload))
        revised = {**self.record, 'etag': '"def"'}
        second = self.ingest(lambda *a, **k: Response(self.payload, '"def"'), revised)
        self.assertNotEqual(first['source_version'], second['source_version'])
        self.assertTrue((self.root / first['artifact_path']).exists())

    def test_invalid_zip_never_commits(self):
        with self.assertRaises(zipfile.BadZipFile):
            self.ingest(lambda *a, **k: Response(b'x' * len(self.payload)))
        self.assertEqual(list(self.root.rglob('receipt-*.json')), [])

    def test_http_precondition_failure_does_not_retry(self):
        requests = []
        def opener(request, timeout):
            requests.append(request)
            raise urllib.error.HTTPError(request.full_url, 412, 'Changed', {}, None)
        with self.assertRaises(urllib.error.HTTPError):
            self.ingest(opener)
        self.assertEqual(len(requests), 1)
        self.assertEqual(list(self.root.rglob('receipt-*.json')), [])

    def test_path_traversal_rejected(self):
        for key in ('../bad.zip', '/bad.zip', 'a/../bad.zip', 'a\\bad.zip'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.ingest(lambda *a, **k: Response(self.payload), {**self.record, 'key': key})

    def test_fresh_session_full_notebook_and_rerun(self):
        downloads = []
        def opener(request, timeout):
            if '?list-type=' in request.full_url:
                return Response(listing('all.zip', len(self.payload)))
            downloads.append(request.full_url)
            return Response(self.payload)
        for expected_status in ('downloaded', 'reused'):
            ns = {}
            with patch('urllib.request.urlopen', opener), patch('builtins.print'):
                exec(CODE[0], ns)
                ns['lakehouse_files_root'] = str(self.root)
                ns['backoff_seconds'] = 0
                for cell in CODE[1:]:
                    exec(cell, ns)
            self.assertEqual(ns['summary']['status'], 'success')
            self.assertEqual(ns['summary'][expected_status], 1)
        self.assertEqual(len(downloads), 1)

    def test_failed_run_persists_failure_and_raises(self):
        def opener(request, timeout):
            if '?list-type=' in request.full_url:
                return Response(listing('all.zip', len(self.payload)))
            raise urllib.error.HTTPError(request.full_url, 404, 'Missing', {}, None)
        ns = {}
        with patch('urllib.request.urlopen', opener), patch('builtins.print'):
            exec(CODE[0], ns)
            ns['lakehouse_files_root'] = str(self.root)
            for cell in CODE[1:-1]:
                exec(cell, ns)
            with self.assertRaisesRegex(RuntimeError, 'Incomplete ingestion'):
                exec(CODE[-1], ns)
        self.assertEqual(ns['summary']['failed'], 1)
        self.assertEqual(ns['summary']['status'], 'failed')

    def test_inventory_only_never_downloads_or_claims_ingestion(self):
        def opener(request, timeout):
            self.assertIn('?list-type=', request.full_url)
            return Response(listing('all.zip', len(self.payload)))
        ns = {}
        with patch('urllib.request.urlopen', opener), patch('builtins.print'):
            exec(CODE[0], ns)
            ns.update(lakehouse_files_root=str(self.root), inventory_only=True)
            for cell in CODE[1:]:
                exec(cell, ns)
        self.assertEqual(ns['summary']['status'], 'inventory_only')
        self.assertEqual(ns['summary']['downloaded'], 0)


if __name__ == '__main__':
    unittest.main()
