import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

// [n] and [?] become links so react-markdown hands them to the `a` renderer below
const withCiteLinks = (text: string) => text.replace(/\[(\d+|\?)\](?!\()/g, (_, c) => `[${c}](#cite-${c === '?' ? 'none' : c})`)

type Props = { text: string; onCite: (id: number) => void; active?: number | null }

export function Answer({ text, onCite, active }: Props) {
  return (
    <div className="prose-answer">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href, children }) => {
            if (href === '#cite-none')
              return (
                <span
                  title="No passage in your documents contains this sentence's figures"
                  className="mx-0.5 inline-flex h-5 items-center rounded-md border border-warn/60 px-1.5 align-[2px] text-[11px] font-bold text-warn"
                >
                  not in your documents
                </span>
              )
            const n = href?.startsWith('#cite-') ? Number(href.slice(6)) : NaN
            if (Number.isFinite(n))
              return (
                <button
                  type="button"
                  onClick={() => onCite(n)}
                  aria-label={`Show source ${n}`}
                  className={`mx-0.5 inline-flex h-5 min-w-5 cursor-pointer items-center justify-center rounded-md px-1 align-[2px] text-[11px] font-bold transition-colors duration-150 ${
                    active === n ? 'bg-ink text-on-orange' : 'bg-orange text-on-orange hover:bg-orange-deep'
                  }`}
                >
                  {n}
                </button>
              )
            return (
              <a href={href} target="_blank" rel="noreferrer" className="text-orange underline">
                {children}
              </a>
            )
          },
        }}
      >
        {withCiteLinks(text)}
      </ReactMarkdown>
    </div>
  )
}
