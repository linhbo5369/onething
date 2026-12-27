// Remember the most recently opened session and proof within this browser tab.
// The backend remains the source of truth for progress, deadlines and evidence.
type HistoryKind = 'session' | 'record'

const memory: Partial<Record<HistoryKind, string>> = {}
const prefix = 'onething:learning-history:v1:'

function read(kind: HistoryKind): string | null {
  try {
    return window.sessionStorage.getItem(prefix + kind)?.trim() || memory[kind] || null
  } catch {
    return memory[kind] || null
  }
}

function remember(kind: HistoryKind, id: string): void {
  const normalized = id.trim()
  if (!normalized) return
  memory[kind] = normalized
  try {
    window.sessionStorage.setItem(prefix + kind, normalized)
  } catch {
    // Navigation still works in memory when browser storage is unavailable.
  }
}

export const readLatestSessionId = (): string | null => read('session')
export const readLatestRecordId = (): string | null => read('record')
export const rememberSessionId = (id: string): void => remember('session', id)
export const rememberRecordId = (id: string): void => remember('record', id)
