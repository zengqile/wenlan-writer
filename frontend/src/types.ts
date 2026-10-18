export type GenreSection = {
  key: string
  heading: string
  purpose: string
  points: string[]
  queries: string[]
}

export type Genre = {
  key: string
  label: string
  short: string
  description: string
  accent: string
  audience: string
  tone: string
  default_length: number
  closing: string
  sections: GenreSection[]
  rules: { id: string; label: string; description: string; severity: string }[]
  keywords: string[]
  sample_prompt: string
  structure_mode: string
}

export type Tenant = {
  id: string
  name: string
  short_name: string
  description: string
  accent: string
  stats: {
    documents: number
    chunks: number
    conversations: number
    completed_runs: number
  }
}

export type Material = {
  id: string
  document_id: string
  title: string
  snippet: string
  content: string
  score: number
  bm25: number
  vector: number
  keywords: string[]
  matched_terms: string[]
  ordinal: number
  citation: number
  section_key: string
}

export type Check = {
  id: string
  label: string
  description: string
  severity: string
  passed: boolean
  detail: string
  excerpt?: string
}

export type Validation = {
  score: number
  deterministic_score: number
  judge_score: number
  passed: boolean
  summary: string
  error_count?: number
  warning_count?: number
  checks: Check[]
  rule_checks: { rule_id: string; passed: boolean; reason: string }[]
  issues: { rule_id: string; severity: string; message: string; excerpt?: string }[]
  suggestions: string[]
  metrics: {
    char_count: number
    headings: number
    citations: number
    materials: number
    target_length: number
  }
  final_text: string
  repaired: boolean
  repair_note: string
  judge: { engine: string; model: string; score: number; passed: boolean }
  judge_error?: string
  engine: string
}

export type Framework = {
  genre: string
  genre_label: string
  confidence: number
  title: string
  audience: string
  tone: string
  length: number
  sections: GenreSection[]
  constraints: {
    word_count: number
    min_citations: number
    must_include: string[]
    avoid: string[]
  }
  rationale: string
  engine: string
}

export type StageInfo = {
  node: 'framework' | 'materials' | 'validation' | string
  label: string
  index: number
  hint: string
  status: 'pending' | 'running' | 'done' | 'warning'
  message?: string
  summary?: string
  detail?: Record<string, unknown>
  elapsed_ms?: number
}

export type MessageMeta = {
  run_id?: string
  genre?: string
  genre_label?: string
  title?: string
  framework?: Framework
  materials?: Material[]
  retrieval?: { queries: string[]; terms: string[]; engine?: string; note?: string }
  validation?: Validation
  trace?: StageInfo[]
  duration_ms?: number
  seeded?: boolean
}

export type Message = {
  id: string
  role: 'user' | 'assistant'
  content: string
  meta: MessageMeta
  created_at: string
}

export type Conversation = {
  id: string
  tenant_id?: string
  title: string
  genre: string
  topic: string
  status: string
  created_at: string
  updated_at: string
  message_count?: number
  messages?: Message[]
}

export type Engine = {
  mode: 'model' | 'offline'
  model: string
  provider: string
  label: string
  detail: string
}

export type Meta = {
  app: string
  version: string
  genres: Genre[]
  tones: { value: string; label: string; hint: string }[]
  lengths: { value: number; label: string; hint: string }[]
  engine: Engine
  pipeline: { key: string; label: string; hint: string }[]
}

export type Overview = {
  tenant: Omit<Tenant, 'stats'>
  stats: Tenant['stats']
  conversations: Conversation[]
  documents: {
    id: string
    title: string
    genre: string
    tags: string[]
    chunk_count: number
    updated_at: string
  }[]
  engine: Engine
}

export type DocumentItem = {
  id: string
  title: string
  genre: string
  tags: string[]
  content: string
  is_seed: boolean
  chunk_count: number
  created_at: string
  updated_at: string
}

export type DraftOptions = {
  prompt: string
  genre: string
  tone: string
  length: number
  useMaterials: boolean
}
