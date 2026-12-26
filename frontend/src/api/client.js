// Единый axios-клиент: подстановка Bearer-токена и обновление токена при 401.
import axios from 'axios'

const TOKEN_KEY = 'invtech_access'
const REFRESH_KEY = 'invtech_refresh'

// Логи запросов/ответов (могут содержать пароли и токены) — только в dev-режиме.
const DEBUG = import.meta.env.DEV

export const tokenStore = {
  getAccess: () => localStorage.getItem(TOKEN_KEY),
  getRefresh: () => localStorage.getItem(REFRESH_KEY),
  set: (access, refresh) => {
    localStorage.setItem(TOKEN_KEY, access)
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear: () => {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

const client = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
})

// Ставим токен на каждый запрос.
client.interceptors.request.use((config) => {
  const token = tokenStore.getAccess()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  if (DEBUG) console.log('[Axios] Запрос:', config.method?.toUpperCase(), config.url)
  return config
})

let refreshPromise = null

// При 401 пробуем обновить access через refresh-токен один раз.
client.interceptors.response.use(
  (response) => {
    if (DEBUG) console.log('[Axios] Ответ:', response.status, response.config.url)
    return response
  },
  async (error) => {
    if (DEBUG) console.log('[Axios] Ошибка:', error.response?.status, error.config?.url, error.message)
    const original = error.config
    if (error.response?.status !== 401 || original._retry) {
      return Promise.reject(error)
    }
    original._retry = true

    const refresh = tokenStore.getRefresh()
    if (!refresh) {
      tokenStore.clear()
      return Promise.reject(error)
    }

    if (!refreshPromise) {
      refreshPromise = axios
        .post('/api/token/refresh/', { refresh })
        .then((res) => {
          tokenStore.set(res.data.access, res.data.refresh)
          return res.data.access
        })
        .catch((e) => {
          tokenStore.clear()
          throw e
        })
        .finally(() => {
          refreshPromise = null
        })
    }

    try {
      const access = await refreshPromise
      original.headers.Authorization = `Bearer ${access}`
      return client(original)
    } catch (e) {
      // Не удалось обновить — выходим из системы.
      window.dispatchEvent(new Event('invtech:unauthorized'))
      return Promise.reject(e)
    }
  },
)

export default client
