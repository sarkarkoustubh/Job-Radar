/**
 * Saved search results in this browser (IndexedDB), so a search the user has run before shows at once
 * while the server checks for anything new.
 *
 * - Entries belong to the signed-in user: the key starts with their id, and everything is deleted on sign-out.
 * - Kept for a day at most, and only the most recent MAX_ENTRIES searches.
 * - Any failure (private mode, storage full, old browser) just means no saved result: never an error.
 */
import { onSignOut, supabase } from './auth'
import type { JobSearchRequest, JobSearchResponse } from './types/api'

const DB_NAME = 'jobradar-cache'
const STORE = 'searches'
const MAX_ENTRIES = 30
export const MAX_AGE_MS = 24 * 60 * 60 * 1000

interface Entry {
  key: string
  savedAt: number
  response: JobSearchResponse
}

let opening: Promise<IDBDatabase | null> | null = null

function open(): Promise<IDBDatabase | null> {
  if (opening) return opening
  opening = new Promise((resolve) => {
    if (typeof indexedDB === 'undefined') return resolve(null)
    try {
      const req = indexedDB.open(DB_NAME, 1)
      req.onupgradeneeded = () => {
        const store = req.result.createObjectStore(STORE, { keyPath: 'key' })
        store.createIndex('savedAt', 'savedAt')
      }
      req.onsuccess = () => resolve(req.result)
      req.onerror = () => resolve(null)
      req.onblocked = () => resolve(null)
    } catch {
      resolve(null)
    }
  })
  return opening
}

function done<T>(req: IDBRequest<T>): Promise<T | undefined> {
  return new Promise((resolve) => {
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => resolve(undefined)
  })
}

async function store(mode: IDBTransactionMode): Promise<IDBObjectStore | null> {
  const db = await open()
  if (!db) return null
  try {
    return db.transaction(STORE, mode).objectStore(STORE)
  } catch {
    return null
  }
}

async function userId(): Promise<string> {
  if (!supabase) return 'local'
  const { data } = await supabase.auth.getSession()
  return data.session?.user.id ?? ''
}

/** Same filters and same sources → same key. Paging and "read the sites again" are not part of it. */
export async function searchKey(req: JobSearchRequest, sources: number[]): Promise<string | null> {
  const user = await userId()
  if (!user) return null
  const { offset: _offset, refresh: _refresh, ...rest } = req
  void _offset
  void _refresh
  return `${user}|${[...sources].sort((a, b) => a - b).join(',')}|${JSON.stringify(rest)}`
}

export async function loadSearch(key: string): Promise<{ response: JobSearchResponse; savedAt: number } | null> {
  const s = await store('readonly')
  if (!s) return null
  const entry = (await done(s.get(key))) as Entry | undefined
  if (!entry) return null
  if (Date.now() - entry.savedAt > MAX_AGE_MS) {
    void store('readwrite').then((w) => w?.delete(key))
    return null
  }
  return { response: entry.response, savedAt: entry.savedAt }
}

export async function saveSearch(key: string, response: JobSearchResponse): Promise<void> {
  const s = await store('readwrite')
  if (!s) return
  try {
    s.put({ key, savedAt: Date.now(), response } satisfies Entry)
    // keep the newest MAX_ENTRIES; drop the rest (and anything past its day)
    const all = ((await done(s.index('savedAt').getAllKeys())) ?? []) as string[]
    const extra = all.length - MAX_ENTRIES
    for (let i = 0; i < extra; i++) s.delete(all[i])
  } catch {
    /* storage full or closed: the search simply is not saved */
  }
}

export async function clearSearches(): Promise<void> {
  const s = await store('readwrite')
  if (!s) return
  await done(s.clear())
}

/** Remove saved searches that belong to anyone but this user (another account used this browser before). */
export async function forgetOtherUsers(user: string): Promise<void> {
  const s = await store('readwrite')
  if (!s) return
  const keys = ((await done(s.getAllKeys())) ?? []) as string[]
  for (const k of keys) if (!k.startsWith(`${user}|`)) s.delete(k)
}

// signing out deletes every saved search from this browser
onSignOut(clearSearches)
