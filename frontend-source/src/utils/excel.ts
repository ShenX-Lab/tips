type ResultRow = Record<string, unknown>;

interface ColumnDef {
  key: string;
  header: string;
}

const FOLDSEEK_COLUMNS: ColumnDef[] = [
  { key: 'target', header: 'Target' },
  { key: 'fident', header: 'Seq. Id.' },
  { key: 'evalue', header: 'Evalue' },
  { key: 'bits', header: 'Bitscore' },
  { key: 'prob', header: 'Prob' },
  { key: 'lddt', header: 'pLDDT' },
  { key: 'qstart', header: 'Query Start' },
  { key: 'qend', header: 'Query End' },
  { key: 'tstart', header: 'Target Start' },
  { key: 'tend', header: 'Target End' },
  { key: 'tlen', header: 'Target Length' },
  { key: 'qcov', header: 'Query Cov.' },
  { key: 'tcov', header: 'Target Cov.' },
  { key: 'alntmscore', header: 'TM-score' },
  { key: 'description', header: 'Description' },
  { key: 'scientificname', header: 'Species' },
  { key: 'taxid', header: 'TaxID' },
];

const MMSEQS_COLUMNS: ColumnDef[] = [
  { key: 'target', header: 'Target' },
  { key: 'fident', header: 'Seq. Id.' },
  { key: 'evalue', header: 'Evalue' },
  { key: 'bits', header: 'Bitscore' },
  { key: 'pident', header: 'Pident' },
  { key: 'qstart', header: 'Query Start' },
  { key: 'qend', header: 'Query End' },
  { key: 'tstart', header: 'Target Start' },
  { key: 'tend', header: 'Target End' },
  { key: 'tlen', header: 'Target Length' },
  { key: 'qcov', header: 'Query Cov.' },
  { key: 'tcov', header: 'Target Cov.' },
  { key: 'description', header: 'Description' },
  { key: 'scientificname', header: 'Species' },
  { key: 'taxid', header: 'TaxID' },
];

const sanitizeCell = (value: unknown): string => {
  const text = value == null ? '' : String(value);
  // 防止以 = + - @ 开头的文本被 Excel 当作公式。
  return /^[=+\-@]/.test(text) ? `'${text}` : text;
};

const columnWidth = (rows: ResultRow[], column: ColumnDef): number => {
  const longest = rows.reduce(
    (max, row) => Math.max(max, sanitizeCell(row[column.key]).length),
    column.header.length,
  );
  return Math.min(60, longest + 2);
};

/**
 * Generate the search-result workbook in the browser.
 *
 * ExcelJS is loaded on demand so it does not inflate the main bundle. The
 * download is fully client-side: the backend never sees the table again.
 */
export async function downloadResultExcel(
  rows: ResultRow[],
  type: 'foldseek' | 'mmseq2',
): Promise<void> {
  const columns = type === 'foldseek' ? FOLDSEEK_COLUMNS : MMSEQS_COLUMNS;
  const ExcelJSModule: any = await import('exceljs');
  const ExcelJS = ExcelJSModule.default ?? ExcelJSModule;

  const workbook = new ExcelJS.Workbook();
  const worksheet = workbook.addWorksheet('Sheet');
  worksheet.columns = columns.map((column) => ({
    header: column.header,
    key: column.key,
    width: columnWidth(rows, column),
  }));

  worksheet.addRows(rows.map((row) => {
    const output: Record<string, string> = {};
    for (const column of columns) {
      output[column.key] = sanitizeCell(row[column.key]);
    }
    return output;
  }));

  worksheet.getRow(1).font = { bold: true };
  worksheet.getRow(1).alignment = { horizontal: 'left' };

  const buffer = await workbook.xlsx.writeBuffer();
  const blob = new Blob([buffer as unknown as ArrayBuffer], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = type === 'foldseek' ? 'foldseekout.xlsx' : 'mmseq2out.xlsx';
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
