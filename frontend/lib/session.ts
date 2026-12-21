/**
 * Browser session identity.
 *
 * The backend scopes saved connections and query history to an
 * `X-Session-ID` header. The id lives in localStorage so it survives
 * closing the tab (it used to live in sessionStorage, which silently
 * dropped every saved connection). Any id left in sessionStorage by an
 * older build is migrated on first read.
 */

const STORAGE_KEY = 'nlquery-session-id';
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

let cached: string | null = null;

/** RFC 4122 v4 UUID. `crypto.randomUUID` only exists in secure contexts. */
function makeUuid(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function safeGet(storage: Storage | undefined): string | null {
  try {
    return storage?.getItem(STORAGE_KEY) ?? null;
  } catch {
    return null;
  }
}

export function getSessionId(): string | null {
  if (typeof window === 'undefined') return null;
  if (cached) return cached;

  let id = safeGet(window.localStorage);
  if (!id || !UUID_RE.test(id)) {
    const legacy = safeGet(window.sessionStorage);
    id = legacy && UUID_RE.test(legacy) ? legacy : makeUuid();
    try {
      window.localStorage.setItem(STORAGE_KEY, id);
      window.sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // Storage can be unavailable (private mode, quota). The id still
      // works for this page view; it just won't persist.
    }
  }
  cached = id;
  return id;
}
