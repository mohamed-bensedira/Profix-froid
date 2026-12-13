import { Component, type ErrorInfo, type ReactNode } from 'react'
import { tr } from '../lib/i18n'

interface Props { children: ReactNode; label?: string }
interface State { error: Error | null }

/** Empêche un défaut d'affichage (donnée inattendue, etc.) de produire un écran blanc : message clair + reprise. */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State { return { error } }

  componentDidCatch(error: Error, info: ErrorInfo) { console.error('UI error', error, info.componentStack) }

  render() {
    if (!this.state.error) return this.props.children
    return <div className="alert alert-error" role="alert" style={{ margin: 24, flexDirection: 'column', alignItems: 'flex-start', gap: 10 }}>
      <strong>{tr('{0} a rencontré un problème d’affichage.', [this.props.label ?? tr('Cette page')])}</strong>
      <span>{tr('Vos données n’ont pas été modifiées. Rechargez la page ou revenez au tableau de bord.')}</span>
      <button className="btn" onClick={() => this.setState({ error: null })}>{tr('Réessayer')}</button>
    </div>
  }
}
