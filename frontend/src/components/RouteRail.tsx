import { ChevronDown, FileText } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useEffect, useRef } from 'react'
import type { Message } from '../api'
import { LINKS } from '../config'

type Props = { message: Message | null; focused: number | null; onFocus: (id: number) => void; pending: string | null }

type StepProps = { title: string; children: React.ReactNode; state?: 'done' | 'stop' | 'skip' | 'working'; i: number }

function Step({ title, children, state = 'done', i }: StepProps) {
  const dot = {
    done: 'border-orange bg-orange',
    stop: 'border-warn bg-warn',
    skip: 'border-line-strong bg-ground',
    working: 'route-working border-orange bg-ground',
  }[state]
  return (
    <li className="route-step relative pl-7" style={{ '--i': i } as React.CSSProperties}>
      <span className={`route-dot absolute top-1 left-0 size-3.5 rounded-full border-2 ${dot}`} aria-hidden />
      <h4 className={`text-sm font-semibold ${state === 'skip' ? 'text-muted' : 'text-ink'}`}>{title}</h4>
      <div className="mt-1 text-[13px] leading-relaxed text-muted">{children}</div>
    </li>
  )
}

function Gate({ best, gate }: { best: number; gate: number }) {
  // bar starts at 0.5: real scores sit between 0.6 and 0.95, a 0-1 bar would squash them
  const pos = (v: number) => Math.min(100, Math.max(0, ((v - 0.5) / 0.5) * 100))
  const pass = best >= gate
  return (
    <div className="mt-3">
      <div className="relative h-2 rounded-full bg-line" role="img" aria-label={`Best match ${best.toFixed(2)}, needs ${gate}`}>
        <div className={`gate-fill absolute inset-y-0 left-0 rounded-full ${pass ? 'bg-orange' : 'bg-warn'}`} style={{ width: `${pos(best)}%`, '--i': 1 } as React.CSSProperties} />
        <div className="absolute -top-1.5 h-5 w-0.5 rounded bg-ink" style={{ left: `${pos(gate)}%` }} />
      </div>
      <div className="relative mt-1.5 h-4 text-[11px] text-muted">
        <span className="absolute -translate-x-1/2" style={{ left: `${pos(gate)}%` }}>
          needs {gate}
        </span>
      </div>
    </div>
  )
}

export function RouteRail({ message, focused, onFocus, pending }: Props) {
  const route = pending ? null : message?.route
  const sources = pending ? [] : message?.sources ?? []
  const cleared = !!route && route.best != null && route.best >= route.gate
  const steps = !route ? 0 : 2 + (route.found ? 1 : 0) + (route.found && route.model ? 1 : 0)
  const refs = useRef<Record<number, HTMLElement | null>>({})
  useEffect(() => {
    if (focused != null) refs.current[focused]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [focused, message?.id])

  return (
    <div className="flex h-full flex-col gap-7 overflow-y-auto px-7 py-7">
      <section>
        <h3 className="text-sm font-semibold text-cream">How this answer was found</h3>
        {pending ? (
          <ol className="relative mt-5 flex flex-col gap-5">
            <Step title="Searching your documents" state="working" i={0}>
              Keyword and meaning search over every passage.
            </Step>
          </ol>
        ) : !route ? (
          <p className="mt-3 text-[13px] leading-relaxed text-muted">Select an answer to see how it was found.</p>
        ) : (
          <ol key={message?.id} className="relative mt-5 flex flex-col gap-5">
            <span className="route-line absolute top-2 bottom-2 left-[6px] w-0.5 bg-line" style={{ '--n': steps } as React.CSSProperties} aria-hidden />
            <Step title="Searched your documents" i={0}>
              Keyword and meaning search, {route.searched} passage{route.searched === 1 ? '' : 's'} compared.
              {route.follow_up.length > 0 && (
                <span className="mt-1 block">
                  Read as a follow-up: searched together with “{route.follow_up.join(' / ')}”.
                </span>
              )}
            </Step>
            <Step title="Relevance check" state={cleared ? 'done' : 'stop'} i={1}>
              {route.best == null ? (
                'Nothing to compare.'
              ) : (
                <>
                  Best match <span className="font-bold text-yellow">{route.best.toFixed(2)}</span>
                  {cleared ? ', clears the bar.' : ', below the bar. Nothing was sent to the language model.'}
                  <Gate best={route.best} gate={route.gate} />
                </>
              )}
            </Step>
            {route.found && (
              <Step title={route.model ? 'Worded by the language model' : 'Language model unavailable'} state={route.model ? 'done' : 'skip'} i={2}>
                {route.model
                  ? `${route.model} was given only these passages and your question. It decides nothing.${
                      route.backup ? ' It is the smaller backup model: the main one was at its free limit.' : ''
                    }`
                  : 'It was at its free limit or not responding, so the passages themselves are shown instead.'}
              </Step>
            )}
            {route.found && route.model && (
              <Step title="Citations checked by the system" state={route.unsupported ? 'stop' : 'done'} i={3}>
                Every sentence is matched to its passage, and every number in it must appear there.
                {route.unsupported > 0 && ` ${route.unsupported} sentence${route.unsupported === 1 ? '' : 's'} failed and ${route.unsupported === 1 ? 'is' : 'are'} marked.`}
              </Step>
            )}
          </ol>
        )}
      </section>

      {sources.length > 0 && (
        <section key={message?.id} className="route-step" style={{ '--i': steps } as React.CSSProperties}>
          <h3 className="text-sm font-semibold text-cream">Sources</h3>
          <ul className="mt-3 flex flex-col gap-2.5">
            {sources.map((s) => {
              const on = focused === s.id
              return (
                <li
                  key={s.id}
                  ref={(el) => { refs.current[s.id] = el }}
                  className={`rounded-2xl border transition-colors duration-150 ${on ? 'border-orange/60 bg-surface-hover' : 'border-line bg-surface'}`}
                >
                  <button
                    type="button"
                    onClick={() => onFocus(on ? -1 : s.id)}
                    aria-expanded={on}
                    className="flex w-full cursor-pointer items-start gap-2.5 rounded-2xl px-4 pt-4 pb-3 text-left text-[13px]"
                  >
                    <span className="mt-px inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-orange px-1 text-[11px] font-bold text-on-orange">
                      {s.id}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block font-semibold text-ink">{s.location}</span>
                      <span className="block truncate text-muted">{s.source}</span>
                    </span>
                    <ChevronDown className={`mt-0.5 size-4 shrink-0 text-muted transition-transform duration-200 ${on ? 'rotate-180' : ''}`} aria-hidden />
                  </button>
                  <div className={`prose-source px-4 pb-4 ${on ? '' : 'source-clamp'}`}>
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{on ? s.full_content : s.content}</ReactMarkdown>
                  </div>
                </li>
              )
            })}
          </ul>
        </section>
      )}

      <footer className="mt-auto border-t border-line pt-5 text-[13px] leading-relaxed text-muted">
        <p className="flex items-center gap-2">
          <FileText className="size-4 text-cream" aria-hidden />
          Free for everyone. No account, no tracking.
        </p>
        <p className="mt-2">
          Built by Dev Garg.{' '}
          <a className="text-ink-soft underline hover:text-ink" href={LINKS.github} target="_blank" rel="noreferrer">
            GitHub
          </a>{' '}
          and{' '}
          <a className="text-ink-soft underline hover:text-ink" href={LINKS.linkedin} target="_blank" rel="noreferrer">
            LinkedIn
          </a>
          .
        </p>
      </footer>
    </div>
  )
}
