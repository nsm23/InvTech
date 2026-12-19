// Запросы к устройствам.
import client from '../api/client'

export async function getDevices() {
  const { data } = await client.get('/devices/')
  return data
}

export async function getMyDevices() {
  const { data } = await client.get('/devices/my_devices/')
  return data
}

export async function getDeviceBySerial(serialNumber) {
  const { data } = await client.get(`/devices/by_serial/?serial_number=${encodeURIComponent(serialNumber)}`)
  return data
}

export async function getDeviceByTabNumber(tabNumber) {
  const { data } = await client.get(`/devices/by_user/?tab_number=${encodeURIComponent(tabNumber)}`)
  return data
}

export async function getDeviceByArm(armName) {
  const { data } = await client.get(`/devices/by_arm/?arm=${encodeURIComponent(armName)}`)
  return data
}

export async function searchDevices(params) {
  const { data } = await client.get('/devices/', { params })
  return data
}

export async function getDeviceHistory(serialNumber) {
  const { data } = await client.get(`/devices/${encodeURIComponent(serialNumber)}/history/`)
  return data
}

export async function getDeviceFullHistory(serialNumber) {
  const { data } = await client.get(`/devices/${encodeURIComponent(serialNumber)}/full_history/`)
  return data
}

export async function massSearchDevices(values, type) {
  const { data } = await client.post('/devices/mass_search/', { values, type })
  return data
}
