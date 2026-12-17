// Карточка устройства: серийный номер, инвентарный номер, статус.
import StatusBadge from './StatusBadge'
import { fullNameOrLogin } from '../../utils/format'

export default function DeviceCard({ device }) {
  return (
    <div className="device-card">
      <div className="d-flex justify-content-between align-items-start gap-2">
        <div>
          <div className="device-name">{device.name || 'Без названия'}</div>
          <div className="device-serial text-muted">С/Н: {device.serial_number || '—'}</div>
        </div>
        <StatusBadge status={device.status} />
      </div>
      <div className="device-meta mt-2">
        <span>Инв. №: {device.inventory_number || '—'}</span>
        <span className="mx-2">·</span>
        <span>{fullNameOrLogin(device.assigned_to || device.mol) || '—'}</span>
      </div>
    </div>
  )
}