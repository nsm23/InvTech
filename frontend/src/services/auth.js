// Запросы к авторизации.
import client from '../api/client'

export async function login(username, password) {
  const { data } = await client.post('/token/', { username, password })
  return data // { access, refresh }
}

// Вход по ЭЦП: отправляем серийный номер сертификата.
export async function loginByCertificateSerial(serial) {
  const { data } = await client.post('/auth/cert/', { certificate_serial: serial })
  return data // { access, refresh, user }
}