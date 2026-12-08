import * as Sentry from '@sentry/react'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import './index.css'

Sentry.init({ dsn: import.meta.env.VITE_SENTRY_DSN, environment: import.meta.env.MODE }) // errors only. IPs are dropped in the Sentry org settings

createRoot(document.getElementById('root')!, {
  onUncaughtError: Sentry.reactErrorHandler(),
  onRecoverableError: Sentry.reactErrorHandler(),
}).render(
  <StrictMode>
    <Sentry.ErrorBoundary
      fallback={
        <p className="mx-auto max-w-[760px] px-5 pt-24 text-ink-soft">
          This page hit a bug and stopped. It has been reported. Reload the page to carry on; your chats are kept.
        </p>
      }
    >
      <App />
    </Sentry.ErrorBoundary>
  </StrictMode>,
)
