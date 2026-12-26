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

export async function getMyStats() {
  const { data } = await client.get('/users/my_stats/')
  return data
}

export async function changePassword(oldPassword, newPassword, confirmPassword) {
  const { data } = await client.post('/users/change_password/', {
    old_password: oldPassword,
    new_password: newPassword,
    confirm_password: confirmPassword,
  })
  return data
}