// Цветной badge статуса устройства или документа.
import { deviceStatusMeta, documentStatusMeta } from '../../utils/constants'

export default function StatusBadge({ status, kind = 'device' }) {
  const meta = kind === 'document' ? documentStatusMeta : deviceStatusMeta
  const { label, color } = meta[status] || { label: status, color: 'secondary' }
  return <span className={`badge text-bg-${color}`}>{label}</span>
}