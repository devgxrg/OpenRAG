import { BookOpen, ChevronDown, TriangleAlert, Plus, Route as RouteIcon, Trash2, Upload, X } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import * as Sentry from '@sentry/react'
import { api, ApiError, type Chat, type Docs, type Job, type Message, type Sample } from './api'
import { Answer } from './components/Answer'
import { Composer } from './components/Composer'
import { DocumentBar, SamplePicker } from './components/Documents'
import { Measured } from './components/Measured'
import { RouteRail } from './components/RouteRail'
import { LIMITS, LINKS, PROOF } from './config'

const EMPTY_DOCS: Docs = { pdfs: [] }

export default function App() {
  const [chats, setChats] = useState<Chat[]>([])
  const [chatId, setChatId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [docs, setDocs] = useState<Docs>(EMPTY_DOCS)
  const [jobs, setJobs] = useState<Job[]>([])
  const [samples, setSamples] = useState<Sample[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [focused, setFocused] = useState<number | null>(null)
  const [pending, setPending] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [menu, setMenu] = useState(false)
  const [sheet, setSheet] = useState(false)
  const [showSamples, setShowSamples] = useState(false)
  const [notices, setNotices] = useState<string[]>([])
  const uploadInput = useRef<HTMLInputElement>(null)
  const [loading, setLoading] = useState(true) // without this a reload flashes the empty first screen
  const bottom = useRef<HTMLDivElement>(null)
  const column = useRef<HTMLDivElement>(null)
  const composer = useRef<HTMLDivElement>(null)
  const lastLeft = useRef<number | null>(null)

  const checkStatus = useCallback(() => api.status().then(setNotices).catch(() => {}), [])

  // server errors already say what happened; anything else is a bug in this page
  const fail = (action: string) => (e: unknown) => {
    if (e instanceof ApiError) return setError(e.message)
    Sentry.captureException(e)
    setError(`Couldn't ${action} because of a bug on this page. It has been reported; reload the page and try again.`)
  }

  const openChat = useCallback(async (id: string) => {
    setChatId(id)
    setMenu(false)
    setError(null)
    setLoading(true)
    const [msgs, d] = await Promise.all([api.messages(id), api.docs(id)])
    setMessages(msgs)
    setDocs(d)
    setLoading(false)
    const last = [...msgs].reverse().find((m) => m.sender === 'bot' && m.route)
    setSelected(last?.id ?? null)
    setFocused(null)
  }, [])

  const newChat = useCallback(async () => {
    const c = await api.newChat()
    setChats((cs) => [c, ...cs])
    await openChat(c.id)
  }, [openChat])

  const started = useRef(false)
  useEffect(() => {
    if (started.current) return // StrictMode runs this twice in dev and made two chats
    started.current = true
    api.samples().then(setSamples).catch(fail('load the sample PDFs'))
    checkStatus()
    api
      .chats()
      .then(async (cs) => {
        setChats(cs)
        if (cs.length) await openChat(cs[0].id)
        else await newChat()
      })
      .catch(fail('load your chats'))
  }, [openChat, newChat, checkStatus])

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end', behavior: 'smooth' })
  }, [messages.length, pending])

  useEffect(() => {
    if (!jobs.length || !chatId) return
    const t = setInterval(async () => {
      const next: Job[] = []
      for (const j of jobs) {
        try {
          const s = await api.job(j.job_id)
          if (s.status === 'failed') setError(`${j.name} could not be added: ${s.error ?? 'processing failed'}`)
          else if (s.status !== 'finished') next.push({ ...j, ...s, name: j.name })
        } catch (e) {
          // 404 = server restarted and lost the job; without this it polls forever
          if (e instanceof ApiError && e.status === 404) setError(`${j.name} could not be added: ${e.message}`)
          else next.push(j)
        }
      }
      if (next.length !== jobs.length) {
        setDocs(await api.docs(chatId))
        checkStatus()
      }
      setJobs(next)
    }, 1000)
    return () => clearInterval(t)
  }, [jobs, chatId, checkStatus])

  const track = (job_id: string, name: string) =>
    setJobs((js) => [...js, { job_id, name, status: 'queued', stage: 'not_processing', progress: 0 }])

  const upload = async (f: File) => {
    if (!chatId) return
    setError(null)
    try {
      track((await api.upload(chatId, f)).job_id, f.name)
    } catch (e) {
      fail(`upload ${f.name}`)(e)
    }
  }

  const addSample = async (id: string) => {
    if (!chatId) return
    setError(null)
    try {
      track((await api.addSample(chatId, id)).job_id, samples.find((s) => s.id === id)?.title ?? id)
    } catch (e) {
      fail('add the sample')(e)
    }
  }

  const removeDoc = async (name: string) => {
    if (!chatId) return
    try {
      await api.removeDoc(chatId, name)
      setDocs(await api.docs(chatId))
    } catch (e) {
      fail(`remove ${name}`)(e)
    }
  }

  const deleteChat = async (id: string) => {
    await api.deleteChat(id)
    const rest = chats.filter((c) => c.id !== id)
    setChats(rest)
    if (id === chatId) (rest.length ? openChat(rest[0].id) : newChat())
  }

  const ask = async (text: string) => {
    if (!chatId) return
    setError(null)
    setPending(text)
    const first = !messages.some((m) => m.sender === 'user')
    if (first) setChats((cs) => cs.map((c) => (c.id === chatId ? { ...c, title: text } : c)))
    try {
      await api.ask(chatId, text)
      const msgs = await api.messages(chatId)
      setMessages(msgs)
      setPending(null)
      setSelected(msgs[msgs.length - 1]?.id ?? null)
      setFocused(null)
      api.chats().then(setChats).catch(() => {})
      // the better title is written in the background, pick it up a bit later
      if (first) setTimeout(() => api.chats().then(setChats).catch(() => {}), 4000)
    } catch (e) {
      fail('send your question')(e)
    } finally {
      setPending(null)
      checkStatus()
    }
  }

  const chat = chats.find((c) => c.id === chatId)
  const selectedMsg = messages.find((m) => m.id === selected) ?? null
  const asked = messages.filter((m) => m.sender === 'user').length
  const hasDocs = docs.pdfs.length > 0
  const busyDocs = jobs.length > 0
  const isEmpty = !loading && !hasDocs && !messages.length
  const railOpen = hasDocs && (!!pending || !!selectedMsg?.route)
  const suggestions = samples.filter((s) => docs.pdfs.some((d) => d.name === s.file)).flatMap((s) => s.questions)

  // the column re-centres when the rail opens; slide it instead of jumping
  useLayoutEffect(() => {
    const els = [column.current, composer.current].filter(Boolean) as HTMLElement[]
    const left = column.current?.getBoundingClientRect().left ?? null
    const from = lastLeft.current
    lastLeft.current = left
    if (from == null || left == null || from === left || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    for (const el of els) {
      el.style.transition = 'none'
      el.style.transform = `translateX(${from - left}px)`
      el.getBoundingClientRect()
      el.style.transition = 'transform 600ms var(--ease-out-expo)'
      el.style.transform = ''
    }
  }, [railOpen])

  const cite = (msgId: string, n: number) => {
    setSelected(msgId)
    setFocused(n)
    if (window.matchMedia('(max-width: 1023px)').matches) setSheet(true)
  }

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex h-16 shrink-0 items-center justify-between gap-6 border-b border-line px-5 lg:px-8">
        <div className="flex min-w-0 items-baseline gap-3.5">
          <span className="text-[11px] font-bold tracking-[0.3em] text-cream uppercase">Dev Garg</span>
          <span className="text-[17px] font-bold">OpenRAG</span>
        </div>
        <dl className="hidden items-baseline gap-7 text-[13px] text-muted md:flex">
          {PROOF.map((p) => (
            <div key={p.label} className="flex items-baseline gap-1.5">
              <dt className="sr-only">{p.label}</dt>
              <dd className="font-bold text-ink tabular-nums">{p.value}</dd>
              <span aria-hidden>{p.label}</span>
            </div>
          ))}
          <Measured />
        </dl>
        <a
          href={LINKS.source}
          target="_blank"
          rel="noreferrer"
          className="inline-flex h-10 shrink-0 items-center rounded-full border border-line-strong px-4 text-[13px] font-medium text-ink transition-colors duration-150 hover:border-cream"
        >
          Source code
        </a>
      </header>

      {notices.length > 0 && (
        <div role="status" className="shrink-0 border-b border-line bg-raised px-5 py-2.5 lg:px-8">
          {notices.map((n) => (
            <p key={n} className="mx-auto flex max-w-[760px] items-start gap-2.5 text-[13px] leading-relaxed text-ink-soft">
              <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warn" aria-hidden />
              {n}
            </p>
          ))}
        </div>
      )}

      <div className={`relative flex min-h-0 flex-1 flex-col ${railOpen ? 'lg:pr-[400px]' : ''}`}>
        <main className="flex min-h-0 flex-1 flex-col">
          <div className="min-h-0 flex-1 overflow-y-auto">
            <div ref={column} className={`mx-auto flex w-full max-w-[760px] flex-col gap-6 px-5 pt-6 pb-6 ${isEmpty ? 'h-full' : 'min-h-full'}`}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setMenu((m) => !m)}
                    aria-expanded={menu}
                    className="inline-flex h-9 max-w-[18rem] cursor-pointer items-center gap-2 rounded-full px-3 text-sm font-semibold text-ink transition-colors duration-150 hover:bg-surface"
                  >
                    <span className="truncate">{chat?.title ?? 'New chat'}</span>
                    <ChevronDown className="size-4 shrink-0 text-muted" aria-hidden />
                  </button>
                  {menu && (
                    <div className="absolute top-11 left-0 z-20 w-72 rounded-2xl border border-line-strong bg-raised p-2 shadow-[0_16px_40px_rgb(0_0_0/0.45)]">
                      <button
                        type="button"
                        onClick={() => newChat().catch(fail('start a new chat'))}
                        className="flex h-10 w-full cursor-pointer items-center gap-2 rounded-xl px-3 text-sm text-ink hover:bg-surface-hover"
                      >
                        <Plus className="size-4 text-orange" aria-hidden /> New chat
                      </button>
                      <ul className="mt-1 max-h-72 overflow-y-auto">
                        {chats.map((c) => (
                          <li key={c.id} className="group flex items-center rounded-xl hover:bg-surface-hover">
                            <button
                              type="button"
                              onClick={() => openChat(c.id).catch(fail('open that chat'))}
                              className={`h-10 min-w-0 flex-1 cursor-pointer truncate px-3 text-left text-sm ${c.id === chatId ? 'text-ink' : 'text-muted'}`}
                            >
                              {c.title}
                            </button>
                            <button
                              type="button"
                              onClick={() => deleteChat(c.id).catch(fail('delete that chat'))}
                              aria-label={`Delete ${c.title}`}
                              className="mr-1 grid size-8 cursor-pointer place-items-center rounded-lg text-muted hover:text-warn"
                            >
                              <Trash2 className="size-3.5" aria-hidden />
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
                {(hasDocs || busyDocs || messages.length > 0) && (
                  <DocumentBar docs={docs} jobs={jobs} onUpload={upload} onRemove={removeDoc} disabled={!chatId} />
                )}
              </div>

              {isEmpty && (
                <section className="flex min-h-0 flex-1 flex-col">
                  <h1 className="text-2xl leading-tight font-bold tracking-tight text-balance md:text-[1.875rem]">
                    Ask your PDFs.
                    <br />
                    Every sentence comes with its page.
                  </h1>
                  <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-muted">Free for everyone, no account, no tracking. Chats are deleted after 7 days.</p>
                  {!showSamples ? (
                  <div className="mt-7 grid max-h-52 min-h-36 flex-1 grid-cols-2 gap-4 sm:max-w-[40rem] md:max-h-72">
                    <button
                      type="button"
                      disabled={busyDocs}
                      onClick={() => uploadInput.current?.click()}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={(e) => {
                        e.preventDefault()
                        const f = e.dataTransfer.files?.[0]
                        if (f) upload(f)
                      }}
                      className="group flex cursor-pointer flex-col justify-between gap-4 rounded-3xl bg-orange p-6 text-left text-on-orange transition-colors duration-150 hover:bg-orange-deep disabled:cursor-wait disabled:opacity-60"
                    >
                      <Upload className="size-6 shrink-0" aria-hidden />
                      <span>
                        <span className="block text-lg font-bold">Upload a PDF</span>
                        <span className="mt-1 block min-h-[2lh] text-[13px] font-medium opacity-80">Click or drop it here. Up to {LIMITS.pages} pages.</span>
                      </span>
                    </button>
                    <button
                      type="button"
                      aria-expanded={showSamples}
                      onClick={() => setShowSamples((v) => !v)}
                      className={`flex cursor-pointer flex-col justify-between gap-4 rounded-3xl border p-6 text-left transition-colors duration-150 ${
                        showSamples ? 'border-cream/60 bg-surface-hover' : 'border-line-strong bg-surface hover:border-cream/50 hover:bg-surface-hover'
                      }`}
                    >
                      <BookOpen className="size-6 shrink-0 text-cream" aria-hidden />
                      <span>
                        <span className="block text-lg font-bold text-ink">Try a sample</span>
                        <span className="mt-1 block min-h-[2lh] text-[13px] text-muted">A paper, a guide or a 1906 scanned patent.</span>
                      </span>
                    </button>
                  </div>
                  ) : (
                    <div className="route-step mt-7 sm:max-w-[40rem]">
                      <SamplePicker samples={samples} onPick={addSample} busy={busyDocs} onBack={() => setShowSamples(false)} />
                    </div>
                  )}
                  <input
                    ref={uploadInput}
                    type="file"
                    accept="application/pdf,.pdf"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0]
                      if (f) upload(f)
                      e.target.value = ''
                    }}
                  />
                </section>
              )}

              {!loading && hasDocs && !messages.length && suggestions.length > 0 && (
                <section className="pt-4">
                  <h2 className="text-sm font-semibold text-cream">Try asking</h2>
                  <div className="mt-3 flex flex-col items-start gap-2">
                    {suggestions.map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => ask(q)}
                        disabled={!!pending}
                        className="cursor-pointer rounded-full border border-line bg-surface px-4 py-2 text-left text-sm text-ink-soft transition-colors duration-150 hover:border-cream/50 hover:text-ink"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </section>
              )}

              {messages.map((m) =>
                m.sender === 'user' ? (
                  <p key={m.id} className="max-w-[85%] self-end rounded-2xl bg-surface-hover px-4 py-3 text-[15px] leading-relaxed">
                    {m.text}
                  </p>
                ) : (
                  <article
                    key={m.id}
                    className={`rounded-2xl border px-5 py-4 transition-colors duration-150 ${
                      m.id === selected ? 'border-line-strong' : 'border-transparent'
                    }`}
                  >
                    <Answer text={m.text} onCite={(n) => cite(m.id, n)} active={m.id === selected ? focused : null} />
                    {m.route && (
                      <button
                        type="button"
                        onClick={() => {
                          setSelected(m.id)
                          setFocused(null)
                          if (window.matchMedia('(max-width: 1023px)').matches) setSheet(true)
                        }}
                        className="mt-3 inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-full px-2.5 text-[12px] text-muted transition-colors duration-150 hover:bg-surface hover:text-ink"
                      >
                        <RouteIcon className="size-3.5" aria-hidden /> How this was found
                      </button>
                    )}
                  </article>
                ),
              )}
              {pending && (
                <>
                  <p className="max-w-[85%] self-end rounded-2xl bg-surface-hover px-4 py-3 text-[15px] leading-relaxed">{pending}</p>
                  <p className="thinking px-5 text-sm text-muted" role="status">
                    Searching your documents
                  </p>
                </>
              )}
              <div ref={bottom} />
            </div>
          </div>

          <div ref={composer} className="mx-auto w-full max-w-[760px] px-5 pb-5">
            {error && (
              <div role="alert" className="mb-3 flex items-start justify-between gap-3 rounded-2xl border border-warn/40 bg-surface px-4 py-3 text-sm text-ink-soft">
                <span>{error}</span>
                <button type="button" onClick={() => setError(null)} aria-label="Dismiss" className="grid size-6 shrink-0 cursor-pointer place-items-center text-muted hover:text-ink">
                  <X className="size-4" aria-hidden />
                </button>
              </div>
            )}
            <Composer
              onSend={ask}
              busy={!!pending}
              disabled={!chatId}
              asked={asked}
              placeholder={hasDocs ? 'Ask about your PDFs' : 'Add a PDF first, then ask about it'}
            />
          </div>
        </main>

        <aside
          aria-label="How this answer was found"
          aria-hidden={!railOpen}
          inert={!railOpen}
          className={`absolute inset-y-0 right-0 hidden w-[400px] border-l border-line bg-raised transition-transform duration-[600ms] ease-(--ease-out-expo) motion-reduce:transition-none lg:block ${
            railOpen ? 'translate-x-0' : 'translate-x-full'
          }`}
        >
          <RouteRail message={selectedMsg} focused={focused} onFocus={setFocused} pending={pending} />
        </aside>
      </div>

      {sheet && (
        <div className="fixed inset-0 z-30 flex flex-col bg-ground lg:hidden" role="dialog" aria-modal="true" aria-label="How this answer was found">
          <div className="flex h-14 shrink-0 items-center justify-end border-b border-line px-3">
            <button type="button" onClick={() => setSheet(false)} aria-label="Close" className="grid size-11 cursor-pointer place-items-center text-muted hover:text-ink">
              <X className="size-5" aria-hidden />
            </button>
          </div>
          <div className="min-h-0 flex-1">
            <RouteRail message={selectedMsg} focused={focused} onFocus={setFocused} pending={pending} />
          </div>
        </div>
      )}
    </div>
  )
}

