import io
import logging
import os
import re
import subprocess
import zipfile
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView

from tips.models import DataInfo

logger = logging.getLogger(__name__)


class SequenceSourceUnavailable(Exception):
    """The local FASTA source or its samtools extractor is unavailable."""


@api_view(['GET'])
def get_pdb_file(request):
    """
    根据 tips_id 返回 PDB 文件，B-factor 列小于 1 的值放大 100 倍。
    GET 参数: tipsid
    """
    tips_id = request.query_params.get('tipsid')
    if not tips_id:
        return Response({'error': 'tipsid parameter is required'},
                        status=status.HTTP_400_BAD_REQUEST)

    pdb_file_name = DataInfo.objects.filter(tips_id=tips_id).values_list('basename', flat=True).first()
    if not pdb_file_name:
        return Response({'error': 'Tips ID not found.'},
                        status=status.HTTP_404_NOT_FOUND)

    match = re.match(r'^(.*?)_at_', pdb_file_name)
    if match:
        filename = match.group(1)
    else:
        return Response({'error': 'Invalid basename format'},
                        status=status.HTTP_400_BAD_REQUEST)
    pdb_file_path = settings.STRUCTURE_DIR / filename / (pdb_file_name + '.pdb')
    if not os.path.exists(pdb_file_path):
        return Response({'error': 'File not found'},
                        status=status.HTTP_404_NOT_FOUND)

    modified_lines = []

    with open(pdb_file_path, 'r') as file:
        for line in file:
            if line.startswith("ATOM"):
                try:
                    original_value = float(line[60:66].strip())
                except ValueError:
                    modified_lines.append(line)
                    continue

                if original_value < 1:
                    modified_value = original_value * 100
                    formatted_value = f"{modified_value:6.2f}"[:6]
                    columns = list(line)
                    columns[60:66] = formatted_value
                    modified_lines.append("".join(columns))
                else:
                    modified_lines.append(line)
            else:
                modified_lines.append(line)

    return HttpResponse(modified_lines, content_type='chemical/x-pdb')


class DownloadData(APIView):
    def post(self, request):
        tips_id = request.data.get('tips_id')
        if not isinstance(tips_id, list) or len(tips_id) == 0:
            return Response({'error': 'tips_id must be a non-empty list'},
                            status=status.HTTP_400_BAD_REQUEST)

        if not all(isinstance(item, str) for item in tips_id):
            return Response({'error': 'tips_id must be a list of strings'},
                            status=status.HTTP_400_BAD_REQUEST)

        if len(tips_id) > 1000:
            return Response(
                {'error': 'The number of protein IDs exceeds the limit of 1000.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # structure / sequence / both
        down_type = request.data.get('down_type', 'structure')
        if down_type not in ('structure', 'sequence', 'both'):
            return Response({'error': 'Download type error'},
                            status=status.HTTP_400_BAD_REQUEST)

        data_infos = list(DataInfo.objects.filter(tips_id__in=tips_id))
        found_ids = {di.tips_id for di in data_infos}
        missing_ids = set(tips_id) - found_ids
        if not found_ids:
            return Response(
                {'error': 'No matching tips_id', 'missing_ids': sorted(missing_ids)},
                status=status.HTTP_404_NOT_FOUND,
            )

        fasta_text = None
        if down_type == 'both':
            try:
                fasta_text = self.get_sequence(found_ids)
            except SequenceSourceUnavailable as exc:
                return Response({'error': str(exc)},
                                status=status.HTTP_503_SERVICE_UNAVAILABLE)
            except subprocess.TimeoutExpired:
                return Response({'error': 'Sequence extraction timed out'},
                                status=status.HTTP_504_GATEWAY_TIMEOUT)
            except subprocess.CalledProcessError as exc:
                return Response({'error': 'Sequence extraction failed', 'details': exc.stderr},
                                status=status.HTTP_400_BAD_REQUEST)
            buffer = self.create_zip_in_memory(data_infos, fasta_text)
            if len(found_ids) == 1:
                response = FileResponse(buffer, as_attachment=True,
                                        filename=f"{next(iter(found_ids))}.zip")
            else:
                response = FileResponse(buffer, as_attachment=True,
                                        filename='select.zip')
        elif down_type == 'structure':
            full_file_paths = [self.get_full_path(di.basename) for di in data_infos]
            missing_files = [path for path in full_file_paths if not os.path.exists(path)]
            if missing_files:
                return Response(
                    {'error': 'Structure file not found'},
                    status=status.HTTP_404_NOT_FOUND,
                )
            if len(full_file_paths) == 1:
                di = data_infos[0]
                full_path = self.get_full_path(di.basename)
                ext = os.path.splitext(full_path)[1]
                filename = f"{next(iter(found_ids))}{ext}"
                response = FileResponse(open(full_file_paths[0], 'rb'),
                                        as_attachment=True, filename=filename)
            else:
                buffer = self.create_zip_in_memory(data_infos, fasta_text)
                response = FileResponse(buffer, as_attachment=True,
                                        filename='select.zip')
        else:
            try:
                fasta_text = self.get_sequence(found_ids)
            except SequenceSourceUnavailable as exc:
                return Response({'error': str(exc)},
                                status=status.HTTP_503_SERVICE_UNAVAILABLE)
            except subprocess.TimeoutExpired:
                return Response({'error': 'Sequence extraction timed out'},
                                status=status.HTTP_504_GATEWAY_TIMEOUT)
            except subprocess.CalledProcessError as exc:
                return Response({'error': 'Sequence extraction failed', 'details': exc.stderr},
                                status=status.HTTP_400_BAD_REQUEST)
            if fasta_text is None:
                return Response({'error': 'Fasta file not found'},
                                status=status.HTTP_404_NOT_FOUND)
            if len(found_ids) == 1:
                filename = f"{next(iter(found_ids))}.fasta"
            else:
                filename = "select.fasta"
            fasta_bytes = BytesIO(fasta_text.encode("utf-8"))
            response = FileResponse(fasta_bytes, as_attachment=True, filename=filename)

        response['X-Warning-Missing-IDs'] = ','.join(sorted(missing_ids))
        return response

    def create_zip_in_memory(self, data_infos, fasta_text):
        found_ids = {di.tips_id for di in data_infos}
        buffer = io.BytesIO()  # 内存中存放 ZIP

        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # 写入 pdb 文件（读取本地文件内容到内存 ZIP）
            if len(found_ids) == 1:
                if fasta_text:
                    zipf.writestr(f"{next(iter(found_ids))}.fasta", fasta_text)
                di = data_infos[0]
                full_path = self.get_full_path(di.basename)
                ext = os.path.splitext(full_path)[1]
                filename = f"{next(iter(found_ids))}{ext}"

                with open(full_path, 'rb') as f:
                    zipf.writestr(filename, f.read())
            else:
                if fasta_text:
                    zipf.writestr("select.fasta", fasta_text)
                for di in data_infos:
                    file_path = self.get_full_path(di.basename)
                    ext = os.path.splitext(file_path)[1]
                    zip_name = f"Structure/{di.tips_id}{ext}"
                    with open(file_path, 'rb') as f:
                        zipf.writestr(zip_name, f.read())

        buffer.seek(0)  # 回到文件开头
        return buffer

    @staticmethod
    def get_full_path(basename):
        name_dir = re.match(r'^(.*?)_at_', basename).group(1)
        logger.debug(f'namedir: {name_dir}')
        return str(settings.STRUCTURE_DIR / name_dir / f'{basename}.pdb')

    @staticmethod
    def get_sequence(seq_list):
        fasta = Path(settings.PROTEIN_FASTA)
        fai = fasta.with_name(fasta.name + '.fai')
        gzi = fasta.with_name(fasta.name + '.gzi')
        if not fasta.is_file() or not fai.is_file() or not gzi.is_file():
            raise SequenceSourceUnavailable(
                'Protein FASTA or its samtools index is unavailable on this server'
            )
        command = ['samtools', 'faidx', str(fasta), *sorted(seq_list)]
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, check=True, timeout=300
            )
        except FileNotFoundError as exc:
            raise SequenceSourceUnavailable(
                'samtools is not installed on this server'
            ) from exc
        return result.stdout
