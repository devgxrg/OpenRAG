import { ArrowLeft, FileText, LoaderCircle, Plus, X } from 'lucide-react'
import { useRef } from 'react'
import type { Docs, Job, Sample } from '../api'
import { LIMITS } from '../config'

const STAGES: Record<string, string> = {
  not_processing: 'Waiting to start',
  extracting_content: 'Reading the pages',
  llama_loading: 'Reading the pages',
  pymupdf_loading: 'Reading the pages',
  extracting_tables: 'Finding tables',
  creating_chunks: 'Splitting into passages',
  adding_to_vector_store: 'Indexing for search',
  saving_metadata: 'Saving',
}

export function stageLabel(job: Job) {
  return job.status === 'queued' ? 'Queued' : STAGES[job.stage] ?? 'Processing'
}

type Props = {
  docs: Docs
  jobs: Job[]
  onUpload: (f: File) => void
  onRemove: (name: string) => void
  disabled: boolean
}

export function DocumentBar({ docs, jobs, onUpload, onRemove, disabled }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const full = docs.pdfs.length + jobs.length >= LIMITS.pdfs
  return (
    <div className="flex flex-wrap items-center gap-2">
      {docs.pdfs.map((d) => (
        <span key={d.name} className="group inline-flex h-9 max-w-full items-center gap-2 rounded-full border border-line bg-surface pr-1.5 pl-3.5 text-[13px] text-ink-soft">
          <FileText className="size-3.5 shrink-0 text-cream" aria-hidden />
          <span className="truncate">{d.name}</span>
          <button
            type="button"
            onClick={() => onRemove(d.name)}
            aria-label={`Remove ${d.name}`}
            className="grid size-6 cursor-pointer place-items-center rounded-full text-muted transition-colors duration-150 hover:bg-surface-hover hover:text-ink"
          >
            <X className="size-3.5" aria-hidden />
          </button>
        </span>
      ))}
      {jobs.map((j) => (
        <span key={j.job_id} className="inline-flex h-9 items-center gap-2 rounded-full border border-orange/40 bg-surface px-3.5 text-[13px] text-ink-soft" role="status">
          <LoaderCircle className="size-3.5 animate-spin text-orange motion-reduce:animate-none" aria-hidden />
          <span className="max-w-48 truncate">{j.name}</span>
          <span className="text-muted">{stageLabel(j)}</span>
        </span>
      ))}
      <button
        type="button"
        disabled={disabled || full}
        onClick={() => input.current?.click()}
        title={full ? `A chat holds up to ${LIMITS.pdfs} PDFs` : `PDF, up to ${LIMITS.pages} pages`}
        className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full border border-dashed border-line-strong px-3.5 text-[13px] text-ink-soft transition-colors duration-150 hover:border-cream hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"
      >
        <Plus className="size-3.5" aria-hidden />
        Add PDF
      </button>
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) onUpload(f)
          e.target.value = ''
        }}
      />
    </div>
  )
}

export function SamplePicker({ samples, onPick, busy, onBack }: { samples: Sample[]; onPick: (id: string) => void; busy: boolean; onBack: () => void }) {
  return (
    <div>
      <ul className="flex flex-col gap-2">
        {samples.map((s) => (
          <li key={s.id}>
            <button
              type="button"
              disabled={busy}
              onClick={() => onPick(s.id)}
              className="flex h-14 w-full cursor-pointer items-center gap-3.5 rounded-2xl border border-line bg-surface px-4 text-left transition-colors duration-150 hover:border-cream/50 hover:bg-surface-hover disabled:cursor-wait disabled:opacity-60"
            >
              <FileText className="size-4 shrink-0 text-cream" aria-hidden />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-ink">{s.title}</span>
                <span className="block truncate text-[12px] text-muted">
                  {s.kind}, {s.pages} pages
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      <button type="button" onClick={onBack} className="mt-3 inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full px-2 text-[13px] text-muted transition-colors duration-150 hover:text-ink">
        <ArrowLeft className="size-3.5" aria-hidden /> Back
      </button>
    </div>
  )
}
