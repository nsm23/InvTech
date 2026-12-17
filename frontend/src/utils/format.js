// Хелперы форматирования.

// 'YYYY-MM-DDTHH:MM:SS...' → 'DD.MM.YYYY HH:MM'
export function formatDateTime(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const dd = String(d.getDate()).padStart(2, '0')
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const yyyy = d.getFullYear()
  const hh = String(d.getHours()).padStart(2, '0')
  const min = String(d.getMinutes()).padStart(2, '0')
  return `${dd}.${mm}.${yyyy} ${hh}:${min}`
}

// Полное имя или логин, если имя пустое.
export function fullNameOrLogin(user) {
  if (!user) return '—'
  if (user.full_name) return user.full_name
  if (typeof user === 'string') return user
  return user.username || user.tab_number || user.id || '—'
}