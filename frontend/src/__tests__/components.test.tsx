import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { ApiError } from '../lib/api'
import { LoginScreen } from '../pages/AuthScreens'

afterEach(() => vi.restoreAllMocks())

function Boom(): never { throw new Error('boom') }

describe('ErrorBoundary', () => {
  it('affiche un message clair au lieu d’un écran blanc', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    render(<ErrorBoundary label="Clients"><Boom /></ErrorBoundary>)
    expect(screen.getByRole('alert')).toHaveTextContent('Clients a rencontré un problème')
  })
  it('rend les enfants quand tout va bien', () => {
    render(<ErrorBoundary><p>ok</p></ErrorBoundary>)
    expect(screen.getByText('ok')).toBeInTheDocument()
  })
})

describe('LoginScreen', () => {
  it('demande le code MFA quand le serveur répond MFA_REQUIRED puis le renvoie', async () => {
    const onLogin = vi.fn()
      .mockRejectedValueOnce(new ApiError('MFA_REQUIRED', 401))
      .mockResolvedValueOnce(undefined)
    const user = userEvent.setup()
    render(<LoginScreen onLogin={onLogin} onForgot={() => {}} />)
    await user.type(screen.getByLabelText('Adresse e-mail'), 'admin@profix.dz')
    await user.type(screen.getByLabelText('Mot de passe'), 'StrongPassword!123')
    await user.click(screen.getByRole('button', { name: /se connecter/i }))
    const code = await screen.findByLabelText(/code de l’application/i)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    await user.type(code, '123456')
    await user.click(screen.getByRole('button', { name: /valider le code/i }))
    await waitFor(() => expect(onLogin).toHaveBeenLastCalledWith('admin@profix.dz', 'StrongPassword!123', '123456'))
  })
  it('affiche l’erreur d’identifiants sans demander de code', async () => {
    const onLogin = vi.fn().mockRejectedValue(new ApiError('Identifiants invalides', 401))
    const user = userEvent.setup()
    render(<LoginScreen onLogin={onLogin} onForgot={() => {}} />)
    await user.type(screen.getByLabelText('Adresse e-mail'), 'a@b.dz')
    await user.type(screen.getByLabelText('Mot de passe'), 'xxxxxxxxxxxx')
    await user.click(screen.getByRole('button', { name: /se connecter/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Identifiants invalides')
    expect(screen.queryByLabelText(/code de l’application/i)).not.toBeInTheDocument()
  })
})
