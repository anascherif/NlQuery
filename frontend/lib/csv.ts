/**
 * CSV export (RFC 4180) with spreadsheet formula-injection protection.
 *
 * Every field is quoted and inner quotes are doubled. Cells that a
 * spreadsheet would treat as a formula (leading = + - @ tab or CR) are
 * prefixed with a single quote so they open as plain text.
 */

import type { CellValue, ResultRow } from './api';

const FORMULA_TRIGGER = /^[=+\-@\t\r]/;

function cellToText(value: CellValue | undefined): string {
  if (value === null || value === undefined) return '';
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

export function csvField(value: CellValue | undefined): string {
  let text = cellToText(value);
  if (FORMULA_TRIGGER.test(text)) text = `'${text}`;
  return `"${text.replace(/"/g, '""')}"`;
}

export function toCsv(columns: string[], rows: ResultRow[]): string {
  const lines = [columns.map((c) => csvField(c)).join(',')];
  for (const row of rows) {
    lines.push(columns.map((c) => csvField(row[c])).join(','));
  }
  return lines.join('\r\n') + '\r\n';
}

export function downloadCsv(filename: string, columns: string[], rows: ResultRow[]) {
  // BOM so Excel opens UTF-8 correctly.
  const blob = new Blob(['\ufeff', toCsv(columns, rows)], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.rel = 'noopener';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
