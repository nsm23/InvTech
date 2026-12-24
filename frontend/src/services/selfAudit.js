import client from '../api/client';

export async function startSelfAudit(tabNumber) {
  const { data } = await client.post('/self-audit/start/', { tab_number: tabNumber });
  return data;
}

export async function getSelfAuditSession(token) {
  const { data } = await client.get(`/self-audit/${token}/`);
  return data;
}

export async function submitSelfAudit(token, deviceId, tabNumber, files) {
  const formData = new FormData();
  formData.append('device_id', deviceId);
  formData.append('tab_number', tabNumber);
  files.forEach(f => formData.append('photos', f));
  const { data } = await client.post(`/self-audit/${token}/submit/`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}
