/**
 * Human-readable names for the backend's guardrail rule identifiers.
 * Unknown identifiers fall back to a tidied version of the raw name.
 */

export interface GuardrailRuleInfo {
  label: string;
  description: string;
}

export const GUARDRAIL_RULES: Record<string, GuardrailRuleInfo> = {
  read_only_statement: {
    label: 'Read-only statement',
    description: 'Only SELECT-style statements are allowed to run.',
  },
  dml_block: {
    label: 'Data changes blocked',
    description: 'INSERT, UPDATE, DELETE and REPLACE never reach the database.',
  },
  ddl_block: {
    label: 'Schema changes blocked',
    description: 'CREATE, ALTER, DROP, TRUNCATE and similar are refused.',
  },
  multiple_statements: {
    label: 'Single statement only',
    description: 'Stacked statements separated by semicolons are refused.',
  },
  comment_strip: {
    label: 'Comments stripped',
    description: 'SQL comments are removed before any other check runs.',
  },
  executable_comment: {
    label: 'Executable comments blocked',
    description: 'MySQL /*! ... */ comments that run code are refused.',
  },
  dangerous_function: {
    label: 'Dangerous functions blocked',
    description: 'Functions such as SLEEP, BENCHMARK and LOAD_FILE are refused.',
  },
  into_clause: {
    label: 'INTO clause blocked',
    description: 'SELECT ... INTO OUTFILE, DUMPFILE or variables is refused.',
  },
  locking_clause: {
    label: 'Locking clauses blocked',
    description: 'FOR UPDATE and LOCK IN SHARE MODE are refused.',
  },
  restricted_table: {
    label: 'Restricted table',
    description: 'System and restricted tables cannot be queried.',
  },
  subquery_depth: {
    label: 'Subquery depth limit',
    description: 'Deeply nested subqueries are refused to protect the server.',
  },
  auto_limit: {
    label: 'LIMIT added',
    description: 'A LIMIT was added because the query did not have one.',
  },
  row_cap: {
    label: 'Row cap applied',
    description: 'The number of returned rows was capped.',
  },
};

export function guardrailRule(name: string): GuardrailRuleInfo {
  const known = GUARDRAIL_RULES[name];
  if (known) return known;
  const label = name.replace(/[_-]+/g, ' ').replace(/^\w/, (c) => c.toUpperCase());
  return { label, description: '' };
}

/** Rules whose presence means the result set may be shorter than the full answer. */
export const TRUNCATING_RULES = new Set(['row_cap', 'auto_limit']);
