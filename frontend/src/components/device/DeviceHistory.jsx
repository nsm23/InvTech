import React, { useState, useEffect } from 'react';
import { getDeviceHistory } from '../../services/devices';
import { formatDateTime } from '../../utils/format';

const DeviceHistory = ({ device, onClose }) => {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const loadHistory = async () => {
      try {
        const data = await getDeviceHistory(device.serial_number);
        setHistory(data || []);
      } catch (err) {
        setError(err.message || 'Ошибка загрузки истории');
      } finally {
        setLoading(false);
      }
    };

    loadHistory();
  }, [device.serial_number]);

  const getChangeTypeIcon = (change) => {
    if (change.changes?.status) return '🔄';
    if (change.changes?.assigned_to) return '👤';
    if (change.changes?.location) return '📍';
    if (change.changes?.arm) return '🔗';
    return '📝';
  };

  const getChangeDescription = (change) => {
    const changes = [];
    
    if (change.changes?.status) {
      changes.push(`Статус: ${change.changes.status.old || '—'} → ${change.changes.status.new}`);
    }
    if (change.changes?.assigned_to) {
      changes.push(`Владелец: ${change.changes.assigned_to.old || '—'} → ${change.changes.assigned_to.new || '—'}`);
    }
    if (change.changes?.location) {
      changes.push(`Локация: ${change.changes.location.old || '—'} → ${change.changes.location.new || '—'}`);
    }
    if (change.changes?.arm) {
      changes.push(`АРМ: ${change.changes.arm.old || '—'} → ${change.changes.arm.new || '—'}`);
    }
    
    return changes.length > 0 ? changes.join('; ') : 'Изменение записи';
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content history-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>📜 История устройства</h2>
          <div className="device-info">
            <span className="device-name">{device.name}</span>
            <span className="device-serial">({device.serial_number})</span>
          </div>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>

        <div className="modal-body">
          {loading && (
            <div className="loading">
              <div className="spinner"></div>
              <p>Загрузка истории...</p>
            </div>
          )}

          {error && (
            <div className="alert alert-error">
              {error}
            </div>
          )}

          {!loading && !error && history.length === 0 && (
            <div className="empty-state">
              <p>История изменений пуста</p>
            </div>
          )}

          {!loading && !error && history.length > 0 && (
            <div className="history-timeline">
              {history.map((item, index) => (
                <div key={item.id || index} className="history-item">
                  <div className="history-date">
                    {formatDateTime(item.history_date)}
                  </div>
                  <div className="history-content">
                    <div className="history-icon">
                      {getChangeTypeIcon(item)}
                    </div>
                    <div className="history-details">
                      <div className="history-change">
                        {getChangeDescription(item)}
                      </div>
                      {item.history_user && (
                        <div className="history-user">
                          Изменил: {item.history_user}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="modal-footer">
          <button className="btn btn-primary" onClick={onClose}>
            Закрыть
          </button>
        </div>
      </div>
    </div>
  );
};

export default DeviceHistory;
