// from the frozen benchmark, one chat per document, original PDFs
export const PROOF = [
  { value: '92%', label: 'answer page retrieved' },
  { value: '4.3%', label: 'wrongly refused' },
]
// v1 = baseline run of the old pipeline (results/20261125T123347Z)
export const MEASURED = [
  { label: 'Text read from scans', before: '36', now: '50' },
  { label: 'Tables read from scans', before: '16', now: '70' },
  { label: 'Right page found, 100 PDFs in one index', before: '41', now: '62' },
  { label: 'My index of 9 such scores', before: '26', now: '59' },
]
export const LINKS = {
  source: 'https://github.com/devgxrg/OpenRAG',
  benchmark: 'https://github.com/devgxrg/OpenRAG#how-its-measured',
  github: 'https://github.com/devgxrg',
  linkedin: 'https://www.linkedin.com/in/devgxrg',
}
export const LIMITS = { questions: 30, pdfs: 5, pages: 30, sizeMb: 50 }
export const HINT = 'Ask complete questions for best results, priority is to show actual grounded results instead of just guessing.'
