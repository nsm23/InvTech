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