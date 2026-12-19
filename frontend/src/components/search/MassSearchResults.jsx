import React, { useState } from 'react';

const MassSearchResults = ({ results, onDeviceSelect }) => {
  const [hoveredDevice, setHoveredDevice] = useState(null);

  if (!results || results.count === 0) {
    return (
      <div className="mass-search-results">
        <div className="empty-state">
          <div className="empty-icon">😕</div>
          <h3>Ничего не найдено</h3>
          <p>Проверьте правильность введённых данных</p>
        </div>
      </div>
    );
  }

  return (
    <div className="mass-search-results">
      <div className="results-header">
        <h3>🔍 Результаты массового поиска</h3>
        <div className="results-stats">
          <span className="stat-badge">
            Найдено: <strong>{results.count}</strong> из {results.searched}
          </span>
        </div>
      </div>

      <div className="results-table-wrapper">
        <table className="results-table">
          <thead>
            <tr>
              <th>№</th>
              <th>Тип</th>
              <th>Наименование</th>
              <th>Серийный номер</th>
              <th>Инвентарный номер</th>
              <th>Статус</th>
              <th>АРМ</th>
            </tr>
          </thead>
          <tbody>
            {results.results.map((device, index) => (
              <React.Fragment key={device.serial_number}>
                <tr
                  className="device-row"
                  onClick={() => onDeviceSelect(device)}
                  onMouseEnter={() => setHoveredDevice(device)}
                  onMouseLeave={() => setHoveredDevice(null)}
                >
                  <td>{index + 1}</td>
                  <td>{device.device_type_display}</td>
                  <td className="device-name-cell">{device.name}</td>
                  <td className="code-cell">{device.serial_number}</td>
                  <td className="code-cell">{device.inventory_number || '—'}</td>
                  <td>
                    <span className={`status-badge status-${device.status.toLowerCase()}`}>
                      {device.status_display || device.status}
                    </span>
                  </td>
                  <td>{device.arm || '—'}</td>
                </tr>
                {/* Предпросмотр при наведении */}
                {hoveredDevice?.serial_number === device.serial_number && (
                  <tr className="preview-row">
                    <td colSpan="7">
                      <div className="device-preview">
                        <div className="preview-section">
                          <strong>👤 Владелец:</strong> {device.assigned_to_full_name || 'Не закреплён'}
                        </div>
                        <div className="preview-section">
                          <strong>📍 Локация:</strong> {device.location_full_address || 'Не указана'}
                        </div>
                        {device.arm && (
                          <div className="preview-section">
                            <strong>🔗 АРМ:</strong> {device.arm}
                          </div>
                        )}
                      </div>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>

      <div className="results-footer">
        <p className="hint">
          💡 Кликните на строку для просмотра полной информации
        </p>
      </div>
    </div>
  );
};

export default MassSearchResults;
