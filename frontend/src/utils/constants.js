// Константы и маппинги: статусы и типы документов → русские подписи и цвета.

// Статусы устройств (совпадают с devices/models.py DeviceStatus)
export const DEVICE_STATUSES = {
  NEW: { label: 'Новый', color: 'info' },
  PVH: { label: 'На складе (ПВХ)', color: 'secondary' },
  ASSIGNED: { label: 'Закреплён', color: 'success' },
  REPAIR: { label: 'В ремонте', color: 'warning' },
  WRITE_OFF: { label: 'На списании', color: 'danger' },
  WRITTEN_OFF: { label: 'Списан', color: 'dark' },
  RESERVED: { label: 'Зарезервирован', color: 'primary' },
}

// Типы документов (docapp/models.py DocumentType)
export const DOCUMENT_TYPES = {
  ACT_TRANSFER: { label: 'Акт приёма-передачи' },
  ACT_WRITEOFF: { label: 'Акт списания' },
}

// Статусы документов (docapp/models.py DocumentStatus)
export const DOCUMENT_STATUSES = {
  DRAFT: { label: 'Черновик', color: 'light' },
  PENDING_USER: { label: 'Ждёт подписи пользователя', color: 'warning' },
  PENDING_MOL: { label: 'Ждёт подписи МОЛ', color: 'warning' },
  COMPLETED: { label: 'Подписан', color: 'success' },
  MANUAL_SIGNED: { label: 'Подписан вручную', color: 'success' },
  REJECTED: { label: 'Отклонён', color: 'danger' },
}

export function deviceStatusMeta(status) {
  return DEVICE_STATUSES[status] || { label: status || '—', color: 'light' }
}

export function documentStatusMeta(status) {
  return DOCUMENT_STATUSES[status] || { label: status || '—', color: 'light' }
}

export function documentTypeMeta(docType) {
  return DOCUMENT_TYPES[docType] || { label: docType || '—' }
}