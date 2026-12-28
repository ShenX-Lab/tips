import logging
import os
import subprocess
import tempfile

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from tips.models import DataInfo
from tips.views.my_module import FileReshape

logger = logging.getLogger(__name__)

MAX_UPLOAD_SIZE = 10 * 1024 * 1024
SEARCH_TIMEOUT = 300


def _allowed_databases():
    return set(DataInfo.objects.values_list('orders', flat=True).distinct())


class QueryByPDB(APIView):
    """Structure search with Foldseek.

    POST multipart/form-data:
        file         PDB file (required unless ``sample`` is true)
        foldseek_db  "All" or one of ``DataInfo.orders``
        sample       true/false; use the bundled 6RKF_A.pdb

    The uploaded file and the result TSV live inside a per-request
    ``TemporaryDirectory`` and are removed before the response is returned.
    """

    def post(self, request):
        foldseek_db = request.data.get('foldseek_db')
        if not isinstance(foldseek_db, str) or not foldseek_db:
            return Response(
                {'error': 'foldseek_db parameter is required'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sample_raw = request.data.get('sample', False)
        sample = sample_raw is True or str(sample_raw).lower() in ('1', 'true', 'yes', 'on')

        try:
            if foldseek_db != 'All' and foldseek_db not in _allowed_databases():
                return Response(
                    {'error': 'Invalid foldseek_db'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if foldseek_db == 'All':
                foldseek_db_path = settings.FOLDSEEK_ALL
            else:
                foldseek_db_path = settings.FOLDSEEK_DIR / f'{foldseek_db}_db' / foldseek_db

            with tempfile.TemporaryDirectory(prefix='tips_pdb_', dir=settings.TIPS_TEMP_DIR) as workdir:
                if sample:
                    pdb_path = os.path.join(
                        settings.BASE_DIR, 'tips', 'data', '6RKF_A.pdb',
                    )
                    if not os.path.exists(pdb_path):
                        return Response(
                            {'error': 'Sample PDB file not found'},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        )
                else:
                    uploaded_file = request.FILES.get('file')
                    if uploaded_file is None:
                        return Response(
                            {'error': 'No PDB file uploaded'},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                    if uploaded_file.size > MAX_UPLOAD_SIZE:
                        return Response(
                            {'error': 'PDB file exceeds the 10 MB limit'},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                    filename = getattr(uploaded_file, 'name', '') or ''
                    if not filename.lower().endswith('.pdb'):
                        return Response(
                            {'error': 'Only .pdb files are supported'},
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    pdb_path = os.path.join(workdir, 'query.pdb')
                    with open(pdb_path, 'wb') as handle:
                        for chunk in uploaded_file.chunks():
                            handle.write(chunk)

                out_file_path = os.path.join(workdir, 'result.tsv')
                tmp_path = os.path.join(workdir, 'tmp')
                os.makedirs(tmp_path, exist_ok=True)

                foldseek_command = [
                    'foldseek', 'easy-search', '--threads', '16',
                    pdb_path, foldseek_db_path, out_file_path, tmp_path,
                    '-s', '9.5', '--max-seqs', '1000', '-e', '0.001', '-c', '0.5',
                    '--prefilter-mode', '1', '--alignment-type', '2',
                    '--cov-mode', '0', '--format-mode', '4', '--format-output',
                    'target,fident,evalue,bits,prob,lddt,qstart,qend,'
                    'tstart,tend,tlen,qcov,tcov,alntmscore',
                ]
                try:
                    subprocess.run(
                        foldseek_command,
                        capture_output=True,
                        text=True,
                        check=True,
                        timeout=SEARCH_TIMEOUT,
                    )
                except FileNotFoundError:
                    return Response(
                        {'error': 'foldseek is not installed on this server'},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
                except subprocess.TimeoutExpired:
                    return Response(
                        {'error': 'Foldseek search timed out'},
                        status=status.HTTP_504_GATEWAY_TIMEOUT,
                    )
                except subprocess.CalledProcessError as exc:
                    logger.error('Foldseek command failed: %s', exc.stderr)
                    return Response(
                        {'error': 'Foldseek command failed', 'details': exc.stderr},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                rows = FileReshape.read_tsv_file(out_file_path, 'foldseek')
                return Response(rows)
        except Exception:
            logger.exception('Structure search failed')
            return Response(
                {'error': 'Internal server error'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
