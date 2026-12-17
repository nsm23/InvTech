// Страница логина: форма username/password, вход по ЭЦП через плагин КриптоПро.
import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { getUserCertificateSerial } from '../services/certificate'

export default function LoginPage() {
  const { isAuthenticated, login, loginByCertificateSerial } = useAuth()
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [certLoading, setCertLoading] = useState(false)

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(username.trim(), password)
      navigate('/dashboard', { replace: true })
    } catch {
      setError('Не удалось войти. Проверьте логин и пароль.')
    } finally {
      setLoading(false)
    }
  }

  async function handleCertificateLogin() {
    setError('')
    setCertLoading(true)
    try {
      const serial = await getUserCertificateSerial()
      await loginByCertificateSerial(serial)
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setError(err.message || 'Вход по ЭЦП не удался. Проверьте сертификат и плагин.')
    } finally {
      setCertLoading(false)
    }
  }

  return (
    <div className="login-wrap">
      <form className="login-card card" onSubmit={handleSubmit}>
        <h1 className="login-title">invTech</h1>
        <p className="login-subtitle">Учёт оборудования</p>
        <div className="mb-3">
          <label className="form-label" htmlFor="login-username">Логин</label>
          <input
            id="login-username"
            className="form-control"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            required
            autoFocus
          />
        </div>
        <div className="mb-3">
          <label className="form-label" htmlFor="login-password">Пароль</label>
          <input
            id="login-password"
            type="password"
            className="form-control"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </div>
        {error && <div className="alert alert-danger py-2">{error}</div>}
        <button type="submit" className="btn btn-primary w-100" disabled={loading}>
          {loading ? 'Вход…' : 'Войти'}
        </button>

        <div className="login-divider">
          <span className="line" />
          <span className="text">или</span>
          <span className="line" />
        </div>

        <button
          type="button"
          className="btn btn-outline-primary w-100"
          disabled={certLoading}
          onClick={handleCertificateLogin}
        >
          {certLoading ? 'Чтение сертификата…' : 'Войти по ЭЦП'}
        </button>
        <p className="login-hint">Требуется плагин КриптоПро</p>
      </form>
    </div>
  )
}