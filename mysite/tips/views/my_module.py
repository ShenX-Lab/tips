import csv

from tips.models import DataInfo


class FileReshape:
    """Turn a raw MMseqs2/Foldseek TSV into rows annotated with TIPS metadata.

    The function is deliberately stateless: it only reads the TSV path it is
    given and never writes another temporary file. The caller owns that path
    (usually inside a ``tempfile.TemporaryDirectory``).
    """

    @staticmethod
    def read_tsv_file(tsv_file_path, out_type):
        with open(tsv_file_path, newline='') as tsvfile:
            reader = csv.DictReader(tsvfile, delimiter='\t')
            rows = list(reader)

        targets = {row['target'] for row in rows if row.get('target')}
        info = {}
        if targets:
            for item in DataInfo.objects.filter(basename__in=targets).order_by('tips_id'):
                info.setdefault(item.basename, item)

        data = []
        for row in rows:
            item = info.get(row.get('target'))
            if item is None or not item.display:
                continue

            row['target'] = item.tips_id
            row['description'] = item.description
            row['scientificname'] = item.species
            row['taxid'] = item.tax_id

            if out_type != 'mmseqs':
                try:
                    row['alntmscore'] = f"{round(min(float(row['alntmscore']), 1), 3):.3f}"
                except (KeyError, TypeError, ValueError):
                    row['alntmscore'] = ''

            data.append(row)

        return data
