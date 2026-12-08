import { LINKS, MEASURED } from '../config'

export function Measured() {
  return (
    <>
      <button type="button" popoverTarget="measured" className="cursor-pointer underline hover:text-ink">
        on a frozen benchmark
      </button>
      <div
        id="measured"
        popover="auto"
        className="inset-auto top-[72px] right-5 m-0 w-[380px] max-w-[calc(100vw-40px)] rounded-2xl border border-line-strong bg-raised p-5 text-ink shadow-[0_16px_40px_rgb(0_0_0/0.45)]"
      >
        <h2 className="text-[15px] font-bold">How it's measured</h2>
        <p className="mt-2 text-[13px] leading-relaxed text-muted">
          1,416 public PDFs with their own answer keys, frozen before building. Scored without the language model.
          Settings come from general principles; the benchmark only confirms them.
        </p>
        <table className="mt-4 w-full text-[13px]">
          <thead className="text-muted">
            <tr>
              <th className="pb-2 text-left font-normal">Score, 0 to 100</th>
              <th className="w-12 pb-2 text-right font-normal">v1</th>
              <th className="w-12 pb-2 text-right font-normal">Now</th>
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {MEASURED.map((m) => (
              <tr key={m.label} className="border-t border-line">
                <td className="py-2 pr-3">{m.label}</td>
                <td className="py-2 text-right text-muted">{m.before}</td>
                <td className="py-2 text-right font-bold">{m.now}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-3 text-[13px] leading-relaxed text-muted">
          Weak spot: of the questions a document can't answer, only 7% are refused.
        </p>
        <a href={LINKS.benchmark} target="_blank" rel="noreferrer" className="mt-3 inline-block text-[13px] underline hover:text-cream">
          Method and full results
        </a>
      </div>
    </>
  )
}
