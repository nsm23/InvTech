// Запросы к документам.
import client from '../api/client';

export async function getDocuments(params = {}) {
  const { data } = await client.get('/documents/', { params });
  return data;
}

export async function getDocument(id) {
  const { data } = await client.get(`/documents/${id}/`);
  return data;
}

export async function getDeviceDocuments(serial) {
  const { data } = await client.get('/documents/', { params: { device_serial: serial } });
  return data;
}

export async function createDocument(payload) {
  const { data } = await client.post('/documents/', payload);
  return data;
}

export async function sendToUser(id) {
  const { data } = await client.post(`/documents/${id}/send-to-user/`);
  return data;
}

export async function signDocument(id) {
  const { data } = await client.post(`/documents/${id}/sign/`);
  return data;
}

export async function cancelDocument(id, reason) {
  const { data } = await client.post(`/documents/${id}/cancel/`, { reason });
  return data;
}

export async function uploadScan(id, file, changeStatus = true) {
  const formData = new FormData();
  formData.append('scan', file);
  formData.append('change_status', changeStatus ? 'true' : 'false');
  const { data } = await client.post(`/documents/${id}/upload-scan/`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function printDocument(id) {
  const response = await client.get(`/documents/${id}/print/`, { responseType: 'blob' });
  const url = window.URL.createObjectURL(new Blob([response.data], { type: 'text/html' }));
  window.open(url, '_blank');
  setTimeout(() => window.URL.revokeObjectURL(url), 60000);
}

export async function getSignSession(token) {
  const { data } = await client.get(`/documents/sign/${token}/`);
  return data;
}

export async function confirmSign(token) {
  const { data } = await client.post(`/documents/sign/${token}/confirm/`, {});
  return data;
}
