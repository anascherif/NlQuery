'use client';

import { useState } from 'react';
import { ChevronDown, ChevronUp, Download, Eye, EyeOff } from 'lucide-react';
import { QueryResult } from '@/lib/types';

interface ResultsTableProps {
  result: QueryResult;
}

export function ResultsTableV2({ result }: ResultsTableProps) {
  const [sortBy, setSortBy] = useState<string | null>(null);
  const [sortDesc, setSortDesc] = useState(false);
  const [rowsPerPage, setRowsPerPage] = useState(10);

  const handleSort = (column: string) => {
    if (sortBy === column) {
      setSortDesc(!sortDesc);
    } else {
      setSortBy(column);
      setSortDesc(false);
    }
  };

  const handleExportCSV = () => {
    const headers = result.columns.join(',');
    const rows = result.rows.map((row) => result.columns.map((col) => row[col]).join(','));
    const csv = [headers, ...rows].join('\n');
    
    const element = document.createElement('a');
    element.setAttribute('href', 'data:text/csv;charset=utf-8,' + encodeURIComponent(csv));
    element.setAttribute('download', 'query-results.csv');
    element.style.display = 'none';
    document.body.appendChild(element);
    element.click();
    document.body.removeChild(element);
  };

  return (
    <div className="glass-panel-accent p-6 animate-fade-in-up space-y-4">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h3 className="text-lg font-semibold text-foreground">Results</h3>
          <p className="text-xs text-muted-foreground mt-1">{result.rows.length} rows returned</p>
        </div>
        <button
          onClick={handleExportCSV}
          className="flex items-center gap-2 px-3 py-2 bg-white/5 hover:bg-white/10 border border-white/10 rounded-lg text-sm text-muted-foreground hover:text-foreground transition-all"
        >
          <Download size={14} />
          Export CSV
        </button>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-lg border border-white/10">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-white/10 bg-white/5">
              {result.columns.map((col) => (
                <th
                  key={col}
                  onClick={() => handleSort(col)}
                  className="px-4 py-3 text-left text-muted-foreground cursor-pointer hover:text-foreground hover:bg-white/10 transition-colors font-medium"
                >
                  <div className="flex items-center gap-1">
                    {col}
                    {sortBy === col && (
                      sortDesc ? <ChevronDown size={14} /> : <ChevronUp size={14} />
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.slice(0, rowsPerPage).map((row, idx) => (
              <tr
                key={idx}
                className="border-b border-white/5 hover:bg-white/5 transition-colors animate-stagger-in"
                style={{ animationDelay: `${idx * 50}ms` }}
              >
                {result.columns.map((col) => (
                  <td key={col} className="px-4 py-3 text-foreground font-mono text-xs">
                    {typeof row[col] === 'number' ? row[col].toLocaleString() : String(row[col])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between pt-4 border-t border-white/10">
        <div className="text-xs text-muted-foreground">
          Showing {Math.min(rowsPerPage, result.rows.length)} of {result.rows.length} rows
        </div>
        <div className="flex items-center gap-4">
          <select
            value={rowsPerPage}
            onChange={(e) => setRowsPerPage(Number(e.target.value))}
            className="appearance-none bg-white/5 border border-white/10 rounded px-2 py-1 text-xs text-foreground cursor-pointer"
          >
            <option value="5">5 rows</option>
            <option value="10">10 rows</option>
            <option value="25">25 rows</option>
            <option value="50">50 rows</option>
          </select>
        </div>
      </div>
    </div>
  );
}
