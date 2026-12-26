import client from '../api/client';
import { saveBlob } from '../utils/download';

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

export async function exportCampaign(id) {
  const response = await client.get(`/inventory/campaigns/${id}/export/`, { responseType: 'blob' });
  saveBlob(new Blob([response.data]), `campaign_${id}_audit.xlsx`);
}

export async function exportReconciliation(id) {
  const response = await client.get(`/inventory/campaigns/${id}/reconciliation/`, { responseType: 'blob' });
  saveBlob(new Blob([response.data]), `reconciliation_${id}.xlsx`);
}

export async function getInventoryStats(campaignId, params = {}) {
  const { data } = await client.get(`/inventory/campaigns/${campaignId}/stats/`, { params });
  return data;
}

export async function getInventoryStatsUsers(campaignId, params = {}) {
  const { data } = await client.get(`/inventory/campaigns/${campaignId}/stats_users/`, { params });
  return data;
}

export async function exportInventoryStats(campaignId, params = {}) {
  const response = await client.get(`/inventory/campaigns/${campaignId}/stats_export/`, { params, responseType: 'blob' });
  saveBlob(new Blob([response.data]), `inventory_stats_${campaignId}.xlsx`);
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
  saveBlob(new Blob([response.data]), `shift_${shiftId}.xlsx`);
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
  saveBlob(new Blob([response.data]), 'scan_template.xlsx');
}

// ==================== Ведомость инвентаризации ====================

export async function getLedgers(campaignId) {
  const { data } = await client.get('/inventory/ledgers/', { params: { campaign: campaignId } });
  return data;
}

export async function uploadLedger(campaignId, file) {
  const formData = new FormData();
  formData.append('campaign', campaignId);
  formData.append('file', file);
  const { data } = await client.post('/inventory/ledgers/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function getLedgerSummary(ledgerId) {
  const { data } = await client.get(`/inventory/ledgers/${ledgerId}/summary/`);
  return data;
}

export async function downloadLedgerTemplate() {
  const response = await client.get('/inventory/ledgers/ledger_template/', { responseType: 'blob' });
  saveBlob(new Blob([response.data]), 'ledger_template.xlsx');
}

export async function getLedgerItems(ledgerId, params = {}) {
  const { data } = await client.get(`/inventory/ledgers/${ledgerId}/items/`, { params });
  return data;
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

// ==================== Результаты сканирования ====================

export async function getAuditResults(params = {}) {
  const { data } = await client.get('/inventory/audit-results/', { params });
  return data;
}

export async function softDeleteResult(id, reason) {
  const { data } = await client.post(`/inventory/audit-results/${id}/soft_delete/`, { reason });
  return data;
}
