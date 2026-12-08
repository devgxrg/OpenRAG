import { ArrowUp } from 'lucide-react'
import { useState } from 'react'
import { HINT, LIMITS } from '../config'

type Props = { onSend: (text: string) => void; busy: boolean; disabled: boolean; asked: number; placeholder: string }

export function Composer({ onSend, busy, disabled, asked, placeholder }: Props) {
  const [text, setText] = useState('')
  const full = asked >= LIMITS.questions
  const send = () => {
    const t = text.trim()
    if (!t || busy || disabled || full) return
    onSend(t)
    setText('')
  }
  return (
    <div>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          send()
        }}
        className="flex items-end gap-3 rounded-2xl border border-line-strong bg-surface p-2.5 pl-5 transition-colors duration-150 focus-within:border-cream/60"
      >
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <textarea
          id="question"
          rows={1}
          value={text}
          disabled={disabled || full}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              send()
            }
          }}
          placeholder={full ? 'This chat has used all its questions. Start a new chat to keep going.' : placeholder}
          className="max-h-40 min-h-11 flex-1 resize-none bg-transparent py-2.5 text-[15px] leading-relaxed text-ink outline-none [field-sizing:content] placeholder:text-muted focus-visible:outline-none disabled:cursor-not-allowed"
        />
        <button
          type="submit"
          disabled={busy || disabled || full || !text.trim()}
          aria-label="Ask"
          className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-full bg-orange text-on-orange transition-colors duration-150 hover:bg-orange-deep disabled:cursor-not-allowed disabled:bg-line-strong disabled:text-muted"
        >
          <ArrowUp className="size-5" aria-hidden />
        </button>
      </form>
      <div className="mt-2.5 flex flex-wrap justify-between gap-x-6 gap-y-1 px-1 text-[12px] text-muted">
        <p>{HINT}</p>
        <p className="tabular-nums">
          {asked} of {LIMITS.questions} questions
        </p>
      </div>
    </div>
  )
}
