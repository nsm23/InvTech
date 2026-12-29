import React, { useState } from 'react';
import StatusBadge from './StatusBadge';
import DeviceDocumentsModal from '../documents/DeviceDocumentsModal';
import DeviceFormModal from '../devices/DeviceFormModal';

const DeviceCard = ({ device, armDevices, onDeviceSelect, onShowHistory, onPrintLabels, onUpdated }) => {
  const [showDocs, setShowDocs] = useState(false);
  const [showEdit, setShowEdit] = useState(false);
  // Иконка типа устройства
  const getDeviceIcon = (type) => {
    const icons = {
      SYSTEM: '🖥️',
      MONITOR: '🖥️',
      LAPTOP: '💻',
      TABLET: '📱',
      PHONE: '📱',
      TA: '☎️',
      RAM: '💾',
      SSD: '💿',
      OTHER: '📦',
    };
    return icons[type] || '📦';
  };

  // Цвет полосы по статусу
  const getStatusColor = (status) => {
    const colors = {
      NEW: '#28a745',
      PVH: '#17a2b8',
      ASSIGNED: '#0070C0',
      REPAIR: '#ffc107',
      WRITE_OFF: '#dc3545',
      WRITTEN_OFF: '#6c757d',
      RESERVED: '#6f42c1',
    };
    return colors[status] || '#6c757d';
  };

  return (
    <div className="device-card" style={{ borderLeft: `4px solid ${getStatusColor(device.status)}` }}>
      {/* Header */}
      <div className="device-card-header">
        <div className="device-main-info">
          <div className="device-icon-title">
            <span className="device-icon">{getDeviceIcon(device.device_type)}</span>
            <div>
              <h2 className="device-name">{device.name || 'Без названия'}</h2>
              <div className="device-meta">
                <span className="device-type">{device.device_type_display}</span>
                <StatusBadge status={device.status} kind="device" />
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Device Info */}
      <div className="device-info-section">
        <h3 className="section-title">📋 Основная информация</h3>
        <div className="info-row">
          <span className="info-label">Серийный номер:</span>
          <span className="info-value code">{device.serial_number || '—'}</span>
        </div>
        {device.inventory_number && (
          <div className="info-row">
            <span className="info-label">Инвентарный номер:</span>
            <span className="info-value code">{device.inventory_number}</span>
          </div>
        )}
        {device.arm && (
          <div className="info-row">
            <span className="info-label">АРМ:</span>
            <span className="info-value code">{device.arm}</span>
          </div>
        )}
        <div className="info-row">
          <span className="info-label">МОЛ:</span>
          <span className="info-value">{device.mol_full_name || '—'}{device.mol_tab_number ? ` (${device.mol_tab_number})` : ''}</span>
        </div>
        {device.notes && (
          <div className="info-row">
            <span className="info-label">Примечания:</span>
            <span className="info-value">{device.notes}</span>
          </div>
        )}
      </div>

      {/* Assigned To */}
      {device.assigned_to && (
        <div className="device-info-section">
          <h3 className="section-title">👤 Закреплён за</h3>
          <div className="employee-info">
            <div className="employee-name">{device.assigned_to_full_name || device.assigned_to?.full_name}</div>
            {device.assigned_to?.tab_number && (
              <div className="employee-tab">Таб. номер: {device.assigned_to.tab_number}</div>
            )}
            {device.assigned_to?.position && (
              <div className="employee-position">{device.assigned_to.position}</div>
            )}
            {device.assigned_to?.department && (
              <div className="employee-department">{device.assigned_to.department}</div>
            )}
          </div>
        </div>
      )}

      {/* Location */}
      {device.location && (
        <div className="device-info-section">
          <h3 className="section-title">📍 Местоположение</h3>
          <div className="location-info">
            {device.location_full_address || device.location?.full_address}
          </div>
        </div>
      )}

      {/* ARM Composition */}
      {device.arm && armDevices && armDevices.length > 0 && (
        <div className="device-info-section">
          <h3 className="section-title">🔗 Состав АРМ {device.arm}</h3>
          <div className="arm-devices-list">
            {armDevices.map(d => (
              <div
                key={d.serial_number}
                className="arm-device-item"
                onClick={() => onDeviceSelect(d)}
              >
                <div className="arm-device-info">
                  <span className="arm-device-icon">{getDeviceIcon(d.device_type)}</span>
                  <div className="arm-device-text">
                    <span className="arm-device-type">{d.device_type_display}</span>
                    <span className="arm-device-name">{d.name}</span>
                    <span className="arm-device-people">МОЛ: {d.mol_full_name || '—'} · 👤 {d.assigned_to_full_name || '—'}</span>
                  </div>
                </div>
                <div className="arm-device-meta">
                  <span className="arm-device-serial">{d.serial_number}</span>
                  <span className="arm-device-link">→</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="device-actions">
        <button className="btn btn-primary" onClick={onShowHistory} title="Просмотреть историю изменений">
          📜 История
        </button>
        <button className="btn btn-success" onClick={onPrintLabels} title="Печать наклеек">
          🏷️ Печать наклеек
        </button>
        <button className="btn btn-secondary" title="Редактировать устройство" onClick={() => setShowEdit(true)}>
          ✏️ Редактировать
        </button>
        <button className="btn btn-secondary" title="Просмотреть документы" onClick={() => setShowDocs(true)}>
          📄 Документы
        </button>
      </div>
      {showDocs && (
        <DeviceDocumentsModal device={device} onClose={() => setShowDocs(false)} />
      )}
      {showEdit && (
        <DeviceFormModal initial={{ ...device, _edit: true }} onClose={() => setShowEdit(false)}
          onSaved={() => { setShowEdit(false); onUpdated?.(); }} />
      )}
    </div>
  );
};

export default DeviceCard;
