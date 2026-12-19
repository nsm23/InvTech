import React, { useState, useEffect } from 'react';
import { getDeviceFullHistory } from '../../services/devices';
import { formatDateTime } from '../../utils/format';

const DeviceHistory = ({ device, onClose }) => {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  
  // Фильтры
  const [filterType, setFilterType] = useState('all');
  const [filterDateFrom, setFilterDateFrom] = useState('');
  const [filterDateTo, setFilterDateTo] = useState('');

  useEffect(() => {
    const loadHistory = async () => {
      try {
        const data = await getDeviceFullHistory(device.serial_number);
        setHistory(data || []);
      } catch (err) {
        setError(err.message || 'Ошибка загрузки истории');
      } finally {
        setLoading(false);
      }
    };

    loadHistory();
  }, [device.serial_number]);

  const getEventIcon = (type) => {
    const icons = {
      status: '🔄',
      owner: '👤',
      location: '📍',
      change: '📝',
      document: '📄',
      inventory: '📦',
    };
    return icons[type] || '📝';
  };

  const getEventLabel = (type) => {
    const labels = {
      status: 'Смена статуса',
      owner: 'Смена владельца',
      location: 'Смена локации',
      change: 'Изменение',
      document: 'Документ',
      inventory: 'Инвентаризация',
    };
    return labels[type] || 'Событие';
  };

  // Применяем фильтры
  const filteredHistory = history.filter(event => {
    // Фильтр по типу
    if (filterType !== 'all' && event.type !== filterType) {
      return false;
    }
    
    // Фильтр по дате
    if (filterDateFrom && new Date(event.date) < new Date(filterDateFrom)) {
      return false;
    }
    if (filterDateTo && new Date(event.date) > new Date(filterDateTo + 'T23:59:59')) {
      return false;
    }
    
    return true;
  });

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

        {/* Фильтры */}
        <div className="history-filters">
          <div className="filter-group">
            <label>Тип операции:</label>
            <select value={filterType} onChange={(e) => setFilterType(e.target.value)}>
              <option value="all">Все</option>
              <option value="status">🔄 Смена статуса</option>
              <option value="owner">👤 Смена владельца</option>
              <option value="location">📍 Смена локации</option>
              <option value="document">📄 Документы</option>
              <option value="inventory">📦 Инвентаризация</option>
            </select>
          </div>
          
          <div className="filter-group">
            <label>С даты:</label>
            <input
              type="date"
              value={filterDateFrom}
              onChange={(e) => setFilterDateFrom(e.target.value)}
            />
          </div>
          
          <div className="filter-group">
            <label>По дату:</label>
            <input
              type="date"
              value={filterDateTo}
              onChange={(e) => setFilterDateTo(e.target.value)}
            />
          </div>
          
          <button
            className="btn-reset-filters"
            onClick={() => {
              setFilterType('all');
              setFilterDateFrom('');
              setFilterDateTo('');
            }}
          >
            Сбросить
          </button>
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

          {!loading && !error && filteredHistory.length === 0 && (
            <div className="empty-state">
              <p>История пуста</p>
            </div>
          )}

          {!loading && !error && filteredHistory.length > 0 && (
            <div className="history-timeline">
              {filteredHistory.map((event, index) => (
                <div key={index} className="history-item">
                  <div className="history-date">
                    {formatDateTime(event.date)}
                  </div>
                  <div className="history-content">
                    <div className="history-icon">
                      {getEventIcon(event.type)}
                    </div>
                    <div className="history-details">
                      <div className="history-type">
                        {getEventLabel(event.type)}
                      </div>
                      <div className="history-description">
                        {event.description}
                      </div>
                      {event.user && (
                        <div className="history-user">
                          {event.user} {event.user_tab && `(${event.user_tab})`}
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
          <span className="history-count">
            Найдено: {filteredHistory.length} из {history.length}
          </span>
          <button className="btn btn-primary" onClick={onClose}>
            Закрыть
          </button>
        </div>
      </div>
    </div>
  );
};

export default DeviceHistory;
