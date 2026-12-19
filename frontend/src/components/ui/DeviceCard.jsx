import React from 'react';
import StatusBadge from './StatusBadge';

const DeviceCard = ({ device, armDevices, onDeviceSelect, onShowHistory }) => {
  return (
    <div className="device-card">
      {/* Header */}
      <div className="device-card-header">
        <div className="device-main-info">
          <h2 className="device-name">{device.name || 'Без названия'}</h2>
          <div className="device-meta">
            <span className="device-type">{device.device_type_display}</span>
            <StatusBadge status={device.status} kind="device" />
          </div>
        </div>
      </div>

      {/* Device Info */}
      <div className="device-info-section">
        <div className="info-row">
          <span className="info-label">Серийный номер:</span>
          <span className="info-value">{device.serial_number || '—'}</span>
        </div>
        {device.inventory_number && (
          <div className="info-row">
            <span className="info-label">Инвентарный номер:</span>
            <span className="info-value">{device.inventory_number}</span>
          </div>
        )}
        {device.arm && (
          <div className="info-row">
            <span className="info-label">АРМ:</span>
            <span className="info-value">{device.arm}</span>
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
                <span className="arm-device-type">{d.device_type_display}</span>
                <span className="arm-device-name">{d.name}</span>
                <span className="arm-device-serial">{d.serial_number}</span>
                <span className="arm-device-link">→</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="device-actions">
        <button className="btn btn-primary" onClick={onShowHistory}>
          📜 История
        </button>
        <button className="btn btn-secondary">
          ✏️ Редактировать
        </button>
        <button className="btn btn-secondary">
          📄 Документы
        </button>
      </div>
    </div>
  );
};

export default DeviceCard;
