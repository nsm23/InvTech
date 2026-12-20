import React, { useState } from 'react';

const LabelPrinterModal = ({ devices, onClose }) => {
  const [selectedDevices, setSelectedDevices] = useState(
    devices.map(d => d.serial_number)
  );

  const toggleDevice = (serial) => {
    setSelectedDevices(prev =>
      prev.includes(serial)
        ? prev.filter(s => s !== serial)
        : [...prev, serial]
    );
  };

  const selectAll = () => {
    setSelectedDevices(devices.map(d => d.serial_number));
  };

  const deselectAll = () => {
    setSelectedDevices([]);
  };

  const downloadCSV = () => {
    const selected = devices.filter(d => selectedDevices.includes(d.serial_number));
    
    // Генерируем CSV
    const headers = ['SerialNumber', 'QR_Serial', 'InventoryNumber', 'QR_Inventory'];
    const rows = selected.map(d => [
      d.serial_number,
      d.serial_number,
      d.inventory_number || '',
      d.inventory_number || ''
    ]);
    
    const csvContent = [
      headers.join(','),
      ...rows.map(row => row.map(cell => `"${cell}"`).join(','))
    ].join('\n');
    
    // Скачиваем файл
    const blob = new Blob(['\ufeff' + csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `labels_${new Date().toISOString().slice(0,10)}.csv`;
    link.click();
  };

  const printSingle = (device) => {
    // Пока просто скачиваем CSV с одним устройством
    const csvContent = [
      'SerialNumber,QR_Serial,InventoryNumber,QR_Inventory',
      `"${device.serial_number}","${device.serial_number}","${device.inventory_number || ''}","${device.inventory_number || ''}"`
    ].join('\n');
    
    const blob = new Blob(['\ufeff' + csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `label_${device.serial_number}.csv`;
    link.click();
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content label-printer-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>🏷️ Печать наклеек</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>

        <div className="modal-body">
          <div className="label-printer-controls">
            <div className="control-buttons">
              <button className="btn btn-small btn-secondary" onClick={selectAll}>
                ✅ Выбрать все
              </button>
              <button className="btn btn-small btn-secondary" onClick={deselectAll}>
                ❌ Снять все
              </button>
            </div>
            <div className="selected-count">
              Выбрано: <strong>{selectedDevices.length}</strong> из {devices.length}
            </div>
          </div>

          <div className="devices-list-labels">
            {devices.map(device => (
              <div
                key={device.serial_number}
                className={`device-label-item ${selectedDevices.includes(device.serial_number) ? 'selected' : ''}`}
              >
                <input
                  type="checkbox"
                  checked={selectedDevices.includes(device.serial_number)}
                  onChange={() => toggleDevice(device.serial_number)}
                  className="device-checkbox"
                />
                <div className="device-label-info">
                  <div className="device-label-name">{device.name}</div>
                  <div className="device-label-serial">SN: {device.serial_number}</div>
                  {device.inventory_number && (
                    <div className="device-label-inv">INV: {device.inventory_number}</div>
                  )}
                </div>
                <button
                  className="btn btn-small btn-primary"
                  onClick={() => printSingle(device)}
                  title="Скачать CSV для одной наклейки"
                >
                  🖨️
                </button>
              </div>
            ))}
          </div>
        </div>

        <div className="modal-footer">
          <button
            className="btn btn-secondary"
            onClick={onClose}
          >
            Отмена
          </button>
          <button
            className="btn btn-primary"
            onClick={downloadCSV}
            disabled={selectedDevices.length === 0}
          >
            📥 Скачать CSV ({selectedDevices.length})
          </button>
        </div>
      </div>
    </div>
  );
};

export default LabelPrinterModal;
