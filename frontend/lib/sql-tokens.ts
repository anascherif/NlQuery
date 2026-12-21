/**
 * A small SQL tokenizer used for syntax highlighting.
 *
 * Output is a list of typed text tokens that components render as React
 * text nodes, so SQL (which can come from model output) is never parsed
 * as HTML.
 */

export type SqlTokenKind =
  | 'keyword'
  | 'function'
  | 'string'
  | 'number'
  | 'comment'
  | 'identifier'
  | 'operator'
  | 'punctuation'
  | 'whitespace'
  | 'text';

export interface SqlToken {
  kind: SqlTokenKind;
  text: string;
}

const KEYWORDS = new Set(
  (
    'select from where join left right inner outer full cross natural on using group by order having limit offset ' +
    'as and or not in is null like between exists distinct all any union intersect except case when then else end ' +
    'asc desc with recursive over partition rows range preceding following current row window interval ' +
    'insert update delete replace into values set create alter drop truncate table view index database ' +
    'grant revoke true false unknown div mod regexp rlike escape lock share for straight_join'
  ).split(' '),
);

const FUNCTIONS = new Set(
  (
    'count sum avg min max coalesce ifnull nullif if concat concat_ws substring substr length char_length ' +
    'lower upper trim ltrim rtrim round floor ceil ceiling abs now curdate curtime date year month day ' +
    'week quarter hour minute second date_format date_add date_sub datediff timestampdiff str_to_date ' +
    'cast convert group_concat row_number rank dense_rank lag lead ntile first_value last_value extract ' +
    'greatest least format sleep benchmark load_file'
  ).split(' '),
);

// Order matters: comments and strings before operators and words.
const PATTERN =
  /(--[^\n]*|#[^\n]*|\/\*[\s\S]*?(?:\*\/|$))|('(?:[^'\\]|\\.|'')*'?|"(?:[^"\\]|\\.|"")*"?)|(`(?:[^`]|``)*`?)|(\b\d+(?:\.\d+)?(?:e[+-]?\d+)?\b)|(\s+)|([A-Za-z_][A-Za-z0-9_$]*)|(<=>|<>|!=|<=|>=|\|\||&&|[=<>+\-*/%!~^&|])|([(),.;])|([\s\S])/gi;

export function tokenizeSql(sql: string): SqlToken[] {
  const tokens: SqlToken[] = [];
  for (const m of sql.matchAll(PATTERN)) {
    const [text, comment, str, ident, num, ws, word, op, punct] = m;
    let kind: SqlTokenKind = 'text';
    if (comment) kind = 'comment';
    else if (str) kind = 'string';
    else if (ident) kind = 'identifier';
    else if (num) kind = 'number';
    else if (ws) kind = 'whitespace';
    else if (word) {
      const lower = word.toLowerCase();
      const next = sql.slice((m.index ?? 0) + word.length).match(/^\s*\(/);
      if (FUNCTIONS.has(lower) && next) kind = 'function';
      else if (KEYWORDS.has(lower)) kind = 'keyword';
      else kind = 'text';
    } else if (op) kind = 'operator';
    else if (punct) kind = 'punctuation';

    const prev = tokens[tokens.length - 1];
    if (prev && prev.kind === kind && (kind === 'text' || kind === 'whitespace')) {
      prev.text += text;
    } else {
      tokens.push({ kind, text });
    }
  }
  return tokens;
}
