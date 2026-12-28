import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from tips.views.file2ui import DownloadData, SequenceSourceUnavailable
from tips.views.my_module import FileReshape


class FileReshapeTests(SimpleTestCase):
    def test_reshapes_and_skips_missing_or_hidden(self):
        header = (
            'target\tfident\tevalue\tbits\tprob\tlddt\tqstart\tqend\t'
            'tstart\ttend\ttlen\tqcov\ttcov\talntmscore\n'
        )
        valid_row = (
            'VALID_AT_1\t90.0\t1e-50\t100\t0.99\t95\t1\t10\t1\t10\t'
            '10\t1.0\t1.0\t1.2\n'
        )
        hidden_row = (
            'HIDDEN_AT_1\t80.0\t1e-20\t80\t0.8\t70\t1\t10\t1\t10\t'
            '10\t0.9\t0.9\t0.8\n'
        )
        missing_row = (
            'MISSING_AT_1\t70.0\t1e-10\t60\t0.7\t60\t1\t10\t1\t10\t'
            '10\t0.8\t0.8\t0.5\n'
        )

        valid = SimpleNamespace(
            basename='VALID_AT_1', tips_id='P000000000001', description='valid',
            species='Species one', tax_id='111', display=True,
        )
        hidden = SimpleNamespace(
            basename='HIDDEN_AT_1', tips_id='P000000000002', description='hidden',
            species='Species two', tax_id='222', display=False,
        )

        with tempfile.NamedTemporaryFile('w', suffix='.tsv', delete=False,
                                         encoding='utf-8') as handle:
            handle.write(header)
            handle.write(valid_row)
            handle.write(hidden_row)
            handle.write(missing_row)
            path = handle.name

        try:
            with patch('tips.views.my_module.DataInfo.objects.filter') as filter_mock:
                filter_mock.return_value.order_by.return_value = [valid, hidden]
                rows = FileReshape.read_tsv_file(path, 'foldseek')
        finally:
            os.unlink(path)

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row['target'], 'P000000000001')
        self.assertEqual(row['description'], 'valid')
        self.assertEqual(row['scientificname'], 'Species one')
        self.assertEqual(row['taxid'], '111')
        self.assertEqual(row['alntmscore'], '1.000')
        self.assertEqual(row['fident'], '90.0')


class ApiValidationTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_query_by_pdb_requires_a_file(self):
        response = self.client.post(
            '/tips_api/query_by_pdb/', {'foldseek_db': 'All'}, format='multipart',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['error'], 'No PDB file uploaded')

    def test_query_by_sequence_requires_a_sequence(self):
        response = self.client.post(
            '/tips_api/query_by_sequence/',
            {'sequence': '', 'mmseqs_db': 'All'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['error'], 'No sequence provided')

    def test_download_data_rejects_empty_ids(self):
        response = self.client.post(
            '/tips_api/download_data/',
            {'tips_id': [], 'down_type': 'structure'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['error'], 'tips_id must be a non-empty list')


class SequenceDownloadTests(SimpleTestCase):
    @staticmethod
    def make_source(tmp):
        fasta = Path(tmp) / 'proteins.faa.gz'
        fasta.write_bytes(b'')
        Path(str(fasta) + '.fai').write_text('')
        Path(str(fasta) + '.gzi').write_bytes(b'')
        return fasta

    def test_get_sequence_uses_samtools_faidx(self):
        with tempfile.TemporaryDirectory() as tmp:
            fasta = self.make_source(tmp)
            with override_settings(PROTEIN_FASTA=fasta), patch(
                'tips.views.file2ui.subprocess.run'
            ) as run_mock:
                run_mock.return_value.stdout = '>P000000000001\nMKTAY\n'
                result = DownloadData.get_sequence(
                    {'P000000000002', 'P000000000001'}
                )
        self.assertEqual(result, '>P000000000001\nMKTAY\n')
        command = run_mock.call_args.args[0]
        self.assertEqual(command, [
            'samtools', 'faidx', str(fasta),
            'P000000000001', 'P000000000002',
        ])
        self.assertTrue(run_mock.call_args.kwargs['check'])

    def test_get_sequence_requires_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            fasta = Path(tmp) / 'proteins.faa.gz'
            fasta.write_bytes(b'')
            with override_settings(PROTEIN_FASTA=fasta):
                with self.assertRaises(SequenceSourceUnavailable):
                    DownloadData.get_sequence({'P000000000001'})

    def test_get_sequence_reports_missing_samtools(self):
        with tempfile.TemporaryDirectory() as tmp:
            fasta = self.make_source(tmp)
            with override_settings(PROTEIN_FASTA=fasta), patch(
                'tips.views.file2ui.subprocess.run',
                side_effect=FileNotFoundError('samtools'),
            ):
                with self.assertRaises(SequenceSourceUnavailable) as caught:
                    DownloadData.get_sequence({'P000000000001'})
        self.assertIn('samtools', str(caught.exception))
