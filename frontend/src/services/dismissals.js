import client from '../api/client';

export async function getDismissals(params = {}) {
  const { data } = await client.get('/dismissals/', { params });
  return data;
}

export async function getDismissal(id) {
  const { data } = await client.get(`/dismissals/${id}/`);
  return data;
}

export async function createDismissal(payload) {
  const { data } = await client.post('/dismissals/', payload);
  return data;
}

export async function updateDismissal(id, payload) {
  const { data } = await client.patch(`/dismissals/${id}/`, payload);
  return data;
}

export async function updateDismissalStatus(id, status) {
  const { data } = await client.post(`/dismissals/${id}/change_status/`, { status });
  return data;
}

export async function getDismissalEquipment(id) {
  const { data } = await client.get(`/dismissals/${id}/equipment/`);
  return data;
}

export async function createDismissalFromEmail(payload) {
  const { data } = await client.post('/dismissals/from-email/', payload);
  return data;
}
