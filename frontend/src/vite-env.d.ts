/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Supabase project address; sign-in is on only when this and the anon key are set. */
  readonly VITE_SUPABASE_URL?: string
  /** Supabase's public "anon" key (safe in the browser: every table is locked with RLS). */
  readonly VITE_SUPABASE_ANON_KEY?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
