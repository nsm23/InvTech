import client from '../api/client';
import { saveBlob } from '../utils/download';

export async function getOverview() {
  const { data } = await client.get('/analytics/overview/');
  return data;
}

export async function getInsights() {
  const { data } = await client.get('/analytics/insights/');
  return data;
}

export async function downloadHistoryTemplate() {
  const response = await client.get('/analytics/history/template/', { responseType: 'blob' });
  saveBlob(new Blob([response.data]), 'history_template.xlsx');
}

export async function uploadHistory(file) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await client.post('/analytics/history/upload/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}
