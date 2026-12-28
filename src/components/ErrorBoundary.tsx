import { Component } from 'react'
import type { ReactNode } from 'react'
import { buttonClasses } from './styles'

type Props = { children: ReactNode }
type State = { error: Error | null }

// Shows a message instead of a blank screen when a page fails to draw.
export default class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 p-8 text-rose-900">
        <h1 className="text-xl font-bold">This page could not be shown</h1>
        <p className="mt-2 text-sm">Your run is still saved on the server. Reload the page, or start again from Upload.</p>
        <p className="mt-2 font-mono text-xs text-rose-700">{this.state.error.message}</p>
        <div className="mt-5 flex gap-3">
          <button type="button" className={buttonClasses.primary} onClick={() => window.location.reload()}>
            Reload
          </button>
          <a href="/" className={buttonClasses.secondary}>
            Back to Upload
          </a>
        </div>
      </div>
    )
  }
}
