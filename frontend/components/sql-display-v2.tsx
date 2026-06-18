'use client';

import { useState } from 'react';
import { Copy, FileText, Edit2, CheckCircle, Play } from 'lucide-react';

interface SqlDisplayProps {
  sql: string;
  onExecute?: (sql: string) => void;
  executionTimeMs?: number;
}

export function SqlDisplayV2({ sql, onExecute, executionTimeMs }: SqlDisplayProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [editedSql, setEditedSql] = useState(sql);
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(isEditing ? editedSql : sql);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleExecuteEdited = () => {
    if (onExecute && editedSql.trim()) {
      onExecute(editedSql);
      setIsEditing(false);
    }
  };

  const syntaxHighlight = (code: string) => {
    const keywords = ['SELECT', 'FROM', 'WHERE', 'JOIN', 'LEFT', 'RIGHT', 'INNER', 'ON', 'GROUP', 'BY', 'ORDER', 'DESC', 'ASC', 'LIMIT', 'AND', 'OR', 'AS', 'COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'HAVING', 'IN', 'NOT', 'BETWEEN', 'LIKE', 'IS', 'NULL', 'DISTINCT', 'CASE', 'WHEN', 'THEN', 'ELSE', 'END', 'UNION', 'ALL'];
    const kwPattern = new RegExp(`\\b(${keywords.join('|')})\\b`, 'gi');
    const parts: { text: string; isHtml: boolean }[] = [];
    let lastIdx = 0;
    for (const m of code.matchAll(kwPattern)) {
      if (m.index! > lastIdx) parts.push({ text: code.slice(lastIdx, m.index!), isHtml: false });
      parts.push({ text: `<span class="text-cyan-400 font-semibold">${m[0]}</span>`, isHtml: true });
      lastIdx = m.index! + m[0].length;
    }
    if (lastIdx < code.length) parts.push({ text: code.slice(lastIdx), isHtml: false });
    return parts.map((p) => {
      if (p.isHtml) return p.text;
      return p.text.replace(/('[^']*'|\b\d+\b)/g, (m) => {
        if (m.startsWith("'")) return `<span class="text-emerald-400">${m}</span>`;
        return `<span class="text-amber-400">${m}</span>`;
      });
    }).join('');
  };

  return (
    <div className="glass-panel-accent p-6 animate-fade-in-up space-y-3">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <FileText size={18} className="text-cyan-400" />
          <h3 className="text-lg font-semibold text-foreground">Generated SQL</h3>
        </div>
        <div className="flex gap-2">
          {isEditing && onExecute && (
            <button
              onClick={handleExecuteEdited}
              className="p-2 hover:bg-emerald-500/20 rounded-lg transition-colors text-emerald-400"
              title="Execute edited SQL"
            >
              <Play size={16} />
            </button>
          )}
          <button
            onClick={() => {
              setIsEditing(!isEditing);
              if (!isEditing) setEditedSql(sql);
            }}
            className="p-2 hover:bg-white/10 rounded-lg transition-colors text-muted-foreground hover:text-foreground"
            title="Edit SQL"
          >
            <Edit2 size={16} />
          </button>
          <button
            onClick={handleCopy}
            className="p-2 hover:bg-white/10 rounded-lg transition-colors text-muted-foreground hover:text-foreground"
            title="Copy SQL"
          >
            {copied ? <CheckCircle size={16} className="text-emerald-400" /> : <Copy size={16} />}
          </button>
        </div>
      </div>

      {isEditing ? (
        <textarea
          value={editedSql}
          onChange={(e) => setEditedSql(e.target.value)}
          className="w-full min-h-32 bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-foreground font-mono text-sm resize-none focus:border-cyan-500/50 outline-none transition-colors"
        />
      ) : (
        <div className="syntax-highlight scan-effect">
          <code dangerouslySetInnerHTML={{ __html: syntaxHighlight(sql) }} className="block whitespace-pre-wrap" />
        </div>
      )}

      <div className="text-xs text-muted-foreground pt-2 flex gap-2">
        {executionTimeMs !== undefined && (
          <span className="px-2 py-1 bg-white/5 rounded">Execution time: {executionTimeMs.toFixed(0)}ms</span>
        )}
        {isEditing && (
          <span className="px-2 py-1 bg-amber-500/10 text-amber-400 rounded">Editing mode — click ▶ to execute</span>
        )}
      </div>
    </div>
  );
}
