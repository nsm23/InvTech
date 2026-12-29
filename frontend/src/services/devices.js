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

export async function createDevice(payload) {
  const { data } = await client.post('/devices/', payload)
  return data
}

export async function updateDevice(serial, payload) {
  const { data } = await client.patch(`/devices/${encodeURIComponent(serial)}/`, payload)
  return data
}

export async function changeDeviceStatus(serial, payload) {
  const { data } = await client.post(`/devices/${encodeURIComponent(serial)}/change_status/`, payload)
  return data
}

export async function setDeviceArm(serial, arm) {
  const { data } = await client.post(`/devices/${encodeURIComponent(serial)}/set_arm/`, { arm })
  return data
}

export async function returnDeviceToPvh(serial) {
  const { data } = await client.post(`/devices/${encodeURIComponent(serial)}/return_to_pvh/`)
  return data
}

export async function downloadDeviceTemplate() {
  const response = await client.get('/devices/import_template/', { responseType: 'blob' })
  const url = window.URL.createObjectURL(new Blob([response.data]))
  const link = document.createElement('a')
  link.href = url
  link.download = 'devices_template.xlsx'
  link.click()
  window.URL.revokeObjectURL(url)
}

export async function importDevicesExcel(file) {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await client.post('/devices/import_excel/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function lookupEmployee(tabNumber) {
  const { data } = await client.get('/employees/lookup/', { params: { tab_number: tabNumber } })
  return data
}
