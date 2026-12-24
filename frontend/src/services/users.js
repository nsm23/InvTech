// Запросы к пользователю.
import client from '../api/client'

export async function getMe() {
  const { data } = await client.get('/users/me/')
  return data
}

export async function lookupUser(tabNumber) {
  const { data } = await client.get('/users/lookup/', { params: { tab_number: tabNumber } })
  return data
}