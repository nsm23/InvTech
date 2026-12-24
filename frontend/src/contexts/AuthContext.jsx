// Глобальное состояние авторизации: токены, пользователь, логин/выход.
import { createContext, useCallback, useEffect, useMemo, useState } from 'react'
import { tokenStore } from '../api/client'
import { login as loginRequest, loginByCertificateSerial } from '../services/auth'
import { getMe } from '../services/users'

export const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [isAuthenticated, setIsAuthenticated] = useState(
    () => Boolean(tokenStore.getAccess()),
  )

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
    setIsAuthenticated(false)
  }, [])

  // Логин по логину/паролю: ставим токены, затем подтягиваем профиль.
  const login = useCallback(async (username, password) => {
    const data = await loginRequest(username, password)
    tokenStore.set(data.access, data.refresh)
    try {
      setUser(await getMe())
    } catch {
      // Профиль не критичен: если запрос не удался, войдём без него.
    }
    setIsAuthenticated(true)
    return data
  }, [])

  // Вход по ЭЦП: принимает серийный номер, полученный из плагина.
  const loginByCertificateSerial = useCallback(async (serial) => {
    const data = await loginByCertificateSerial(serial)
    tokenStore.set(data.access, data.refresh)
    setUser(data.user || null)
    setIsAuthenticated(true)
    return data
  }, [])

  // Если access истёк и refresh не удался — client.js шлёт событие,
  // а мы переводим приложение на страницу логина.
  useEffect(() => {
    const onUnauthorized = () => logout()
    window.addEventListener('invtech:unauthorized', onUnauthorized)
    return () => window.removeEventListener('invtech:unauthorized', onUnauthorized)
  }, [logout])

  // При старте/обновлении страницы: если токен есть, а профиль не загружен —
  // подтягиваем свежий профиль (роли и т.д.) с сервера.
  useEffect(() => {
    if (isAuthenticated && !user) {
      getMe().then(setUser).catch(() => {})
    }
  }, [isAuthenticated, user])

  const value = useMemo(
    () => ({ isAuthenticated, user, login, loginByCertificateSerial, logout }),
    [isAuthenticated, user, login, loginByCertificateSerial, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}