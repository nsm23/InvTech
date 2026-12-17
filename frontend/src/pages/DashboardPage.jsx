// Главная: приветствие, статистика устройств, последние документы.
import { useEffect, useMemo, useState } from 'react'
import Header from '../components/layout/Header'
import StatCard from '../components/ui/StatCard'
import StatusBadge from '../components/ui/StatusBadge'
import { useAuth } from '../hooks/useAuth'
import { getDevices } from '../services/devices'
import { getDocuments } from '../services/documents'
import { DEVICE_STATUSES, DOCUMENT_TYPES, documentTypeMeta } from '../utils/constants'
import { formatDateTime, fullNameOrLogin } from '../utils/format'

const STAT_ORDER = ['ASSIGNED', 'PVH', 'REPAIR', 'WRITTEN_OFF', 'RESERVED', 'WRITE_OFF']

export default function DashboardPage() {
  const { user } = useAuth()
  const [devices, setDevices] = useState([])
  const [documents, setDocuments] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    Promise.all([getDevices(), getDocuments()])
      .then(([devData, docData]) => {
        if (cancelled) return
        setDevices(devData)
        setDocuments(docData)
      })
      .catch(() => {
        if (!cancelled) setError('Не удалось загрузить данные.')
      })
    return () => {
      cancelled = true
    }
  }, [])

  const stats = useMemo(() => {
    const byStatus = {}
    for (const d of devices) {
      byStatus[d.status] = (byStatus[d.status] || 0) + 1
    }
    const cards = STAT_ORDER.filter((s) => byStatus[s]).map((s) => ({
      status: s,
      count: byStatus[s],
      label: DEVICE_STATUSES[s]?.label || s,
      color: DEVICE_STATUSES[s]?.color || 'secondary',
    }))
    return cards
  }, [devices])

  const recentDocs = documents.slice(0, 5)

  return (
    <div>
      <Header />
      <main className="container py-4">
        <h1 className="h3 mb-1">Здравствуйте, {user ? fullNameOrLogin(user) : ''}</h1>
        <p className="text-muted">Всего устройств в системе: {devices.length}</p>

        {error && <div className="alert alert-danger">{error}</div>}

        <div className="stats-grid">
          <StatCard label="Всего" count={devices.length} color="secondary" />
          {stats.map((s) => (
            <StatCard key={s.status} label={s.label} count={s.count} color={s.color} />
          ))}
        </div>

        <h2 className="h4 mt-5 mb-3">Последние документы</h2>
        {recentDocs.length === 0 ? (
          <p className="text-muted">Пока нет документов.</p>
        ) : (
          <div className="table-responsive">
            <table className="table table-striped align-middle">
              <thead>
                <tr>
                  <th>Тип</th>
                  <th>Устройство</th>
                  <th>С/Н</th>
                  <th>Статус</th>
                  <th>Дата</th>
                </tr>
              </thead>
              <tbody>
                {recentDocs.map((doc) => (
                  <tr key={doc.id}>
                    <td>{documentTypeMeta[doc.doc_type]?.label || DOCUMENT_TYPES[doc.doc_type]?.label || doc.doc_type}</td>
                    <td>{doc.device_name || '—'}</td>
                    <td>{doc.serial_number || '—'}</td>
                    <td><StatusBadge status={doc.status} kind="document" /></td>
                    <td>{formatDateTime(doc.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  )
}