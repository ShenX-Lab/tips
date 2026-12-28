import logging
import os
import subprocess
import tempfile

from django.conf import settings
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from tips.models import DataInfo
from tips.views.my_module import FileReshape

logger = logging.getLogger(__name__)

SEARCH_TIMEOUT = 300
MAX_SEQUENCE_LENGTH = 1_000_000


def _allowed_databases():
    return set(DataInfo.objects.values_list('orders', flat=True).distinct())


@api_view(['POST'])
def query_by_sequence(request):
    """Sequence search with MMseqs2.

    POST JSON:
        sequence    raw sequence or FASTA (required)
        mmseqs_db   "All" or one of ``DataInfo.orders``

    Everything is written inside a per-request ``TemporaryDirectory`` and
    removed before the response is returned.
    """
    data = request.data
    mmseqs_db = data.get('mmseqs_db')
    sequence = data.get('sequence')

    if not sequence:
        return Response({'error': 'No sequence provided'},
                        status=status.HTTP_400_BAD_REQUEST)
    if not isinstance(sequence, str):
        return Response({'error': 'sequence must be a string'},
                        status=status.HTTP_400_BAD_REQUEST)
    if len(sequence) > MAX_SEQUENCE_LENGTH:
        return Response({'error': 'Sequence is too long'},
                        status=status.HTTP_400_BAD_REQUEST)
    if not isinstance(mmseqs_db, str) or not mmseqs_db:
        return Response({'error': 'mmseqs_db parameter is required'},
                        status=status.HTTP_400_BAD_REQUEST)

    try:
        if mmseqs_db != 'All' and mmseqs_db not in _allowed_databases():
            return Response({'error': 'Invalid mmseqs_db'},
                            status=status.HTTP_400_BAD_REQUEST)

        if mmseqs_db == 'All':
            mmseqs_db_path = settings.MMSEQS_ALL
        else:
            mmseqs_db_path = settings.MMSEQS_DIR / f'{mmseqs_db}_db' / mmseqs_db

        with tempfile.TemporaryDirectory(prefix='tips_seq_', dir=settings.TIPS_TEMP_DIR) as workdir:
            seq_path = os.path.join(workdir, 'query.faa')
            if not sequence.startswith('>'):
                content = f'>query_sequence\n{sequence}\n'
            else:
                lines = sequence.splitlines()
                if len(lines) < 2:
                    return Response({'error': 'Please check your input data!'},
                                    status=status.HTTP_400_BAD_REQUEST)
                content = f'{sequence}\n'

            with open(seq_path, 'w', encoding='utf-8') as handle:
                handle.write(content)

            out_file_path = os.path.join(workdir, 'result.tsv')
            tmp_path = os.path.join(workdir, 'tmp')
            os.makedirs(tmp_path, exist_ok=True)

            mmseq_command = [
                'mmseqs', 'easy-search', '--threads', '16',
                seq_path, mmseqs_db_path, out_file_path, tmp_path,
                '--max-seqs', '1000', '-s', '9.5', '--prefilter-mode', '1',
                '-e', '0.001', '--cov-mode', '0', '--format-mode', '4',
                '--format-output',
                'target,fident,evalue,bits,pident,qstart,qend,'
                'tstart,tend,tlen,qcov,tcov',
            ]
            try:
                subprocess.run(
                    mmseq_command,
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=SEARCH_TIMEOUT,
                )
            except FileNotFoundError:
                return Response({'error': 'mmseqs is not installed on this server'},
                                status=status.HTTP_503_SERVICE_UNAVAILABLE)
            except subprocess.TimeoutExpired:
                return Response({'error': 'MMseqs search timed out'},
                                status=status.HTTP_504_GATEWAY_TIMEOUT)
            except subprocess.CalledProcessError as exc:
                logger.error('MMseqs command failed: %s', exc.stderr)
                return Response({'error': 'Command failed', 'details': exc.stderr},
                                status=status.HTTP_400_BAD_REQUEST)

            return Response(FileReshape.read_tsv_file(out_file_path, 'mmseqs'))
    except Exception:
        logger.exception('Sequence search failed')
        return Response({'error': 'Internal server error'},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)
