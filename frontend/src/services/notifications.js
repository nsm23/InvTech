// Запросы к уведомлениям.
import client from '../api/client'

export async function getUnreadCount() {
  const { data } = await client.get('/notifications/unread_count/')
  return data
}

export async function markAllRead() {
  const { data } = await client.post('/notifications/mark_all_read/')
  return data
}