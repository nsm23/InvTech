import client from '../api/client';

// ==================== Кампании инвентаризации ====================

export async function getCampaigns() {
  const { data } = await client.get('/inventory/campaigns/');
  return data;
}

export async function startCampaign(payload) {
  const { data } = await client.post('/inventory/campaigns/', payload);
  return data;
}

export async function finishCampaign(id) {
  const { data } = await client.post(`/inventory/campaigns/${id}/finish/`);
  return data;
}

export async function getCommissions(params = {}) {
  const { data } = await client.get('/inventory/commissions/', { params });
  return data;
}

export async function createCommission(payload) {
  const { data } = await client.post('/inventory/commissions/', payload);
  return data;
}

export async function updateCommission(id, payload) {
  const { data } = await client.patch(`/inventory/commissions/${id}/`, payload);
  return data;
}

// ==================== Смены ====================

export async function getShifts(params = {}) {
  const { data } = await client.get('/inventory/shifts/', { params });
  return data;
}

export async function getInspectors() {
  const { data } = await client.get('/inventory/shifts/inspectors/');
  return data;
}

export async function openShiftFor(inspectorId) {
  const { data } = await client.post('/inventory/shifts/open_for/', { inspector_id: inspectorId });
  return data;
}

export async function closeShift(id) {
  const { data } = await client.post(`/inventory/shifts/${id}/close/`);
  return data;
}

export async function pauseShift(id) {
  const { data } = await client.post(`/inventory/shifts/${id}/pause/`);
  return data;
}

export async function resumeShift(id) {
  const { data } = await client.post(`/inventory/shifts/${id}/resume/`);
  return data;
}

export async function getLocations(params = {}) {
  const { data } = await client.get('/locations/', { params });
  return data;
}

export async function setShiftLocation(shiftId, locationId) {
  const { data } = await client.post(`/inventory/shifts/${shiftId}/set_location/`, { location_id: locationId });
  return data;
}

export async function scanInShift(shiftId, serial) {
  const { data } = await client.post(`/inventory/shifts/${shiftId}/scan/`, { serial });
  return data;
}

export async function exportShift(shiftId) {
  const response = await client.get(`/inventory/shifts/${shiftId}/export/`, { responseType: 'blob' });
  // Скачиваем файл
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.download = `shift_${shiftId}.xlsx`;
  link.click();
  window.URL.revokeObjectURL(url);
}

// ==================== Массовая загрузка в комиссию ====================

export async function bulkUploadCommission(commissionId, { serials, file }) {
  const formData = new FormData();
  if (file) {
    formData.append('file', file);
  } else {
    formData.append('serials', JSON.stringify(serials));
  }
  const { data } = await client.post(`/inventory/commissions/${commissionId}/bulk_upload/`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function downloadCommissionTemplate(commissionId) {
  const response = await client.get(`/inventory/commissions/${commissionId}/scan_template/`, { responseType: 'blob' });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'scan_template.xlsx';
  link.click();
  window.URL.revokeObjectURL(url);
}

// ==================== Проверка самоинвентаризации ====================

export async function getSelfAuditResults(params = {}) {
  const { data } = await client.get('/inventory/self-audit-results/', { params });
  return data;
}

export async function verifySelfAudit(id) {
  const { data } = await client.post(`/inventory/self-audit-results/${id}/verify/`);
  return data;
}

export async function rejectSelfAudit(id, reason) {
  const { data } = await client.post(`/inventory/self-audit-results/${id}/reject/`, { reason });
  return data;
}

// ==================== Ведомость инвентаризации ====================

export async function getLedgers(commissionId) {
  const { data } = await client.get('/inventory/ledgers/', { params: { commission: commissionId } });
  return data;
}

export async function uploadLedger(commissionId, file) {
  const formData = new FormData();
  formData.append('commission', commissionId);
  formData.append('file', file);
  const { data } = await client.post('/inventory/ledgers/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function downloadLedgerTemplate() {
  const response = await client.get('/inventory/ledgers/ledger_template/', { responseType: 'blob' });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'ledger_template.xlsx';
  link.click();
  window.URL.revokeObjectURL(url);
}

export async function getLedgerItems(ledgerId) {
  const { data } = await client.get(`/inventory/ledgers/${ledgerId}/items/`);
  return data;
}

// ==================== Результаты сканирования ====================

export async function getAuditResults(params = {}) {
  const { data } = await client.get('/inventory/audit-results/', { params });
  return data;
}

export async function softDeleteResult(id, reason) {
  const { data } = await client.post(`/inventory/audit-results/${id}/soft_delete/`, { reason });
  return data;
}
