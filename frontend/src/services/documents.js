// Запросы к документам.
import client from '../api/client'

export async function getDocuments() {
  const { data } = await client.get('/documents/')
  return data
}

export async function getDocument(id) {
  const { data } = await client.get(`/documents/${id}/`)
  return data
}