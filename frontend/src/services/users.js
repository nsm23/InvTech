// Запросы к пользователю.
import client from '../api/client'

export async function getMe() {
  const { data } = await client.get('/users/me/')
  return data
}