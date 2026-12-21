import React, { useEffect, useState } from 'react';
import { getDashboardStats } from '../../services/dashboard';

const DashboardStats = ({ compact = false }) => {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const loadStats = async () => {
      try {
        const data = await getDashboardStats();
        setStats(data);
      } catch (err) {
        setError(err.message || 'Ошибка загрузки статистики');
      } finally {
        setLoading(false);
      }
    };

    loadStats();
  }, []);

  if (loading) {
    return (
      <div className="dashboard-stats-loading">
        <div className="spinner"></div>
        <p>Загрузка статистики...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="alert alert-error">
        {error}
      </div>
    );
  }

  if (!stats) {
    return null;
  }

  return (
    <div className={`dashboard-stats ${compact ? 'compact' : ''}`}>
      {/* Сотрудники */}
      <div className="stats-section">
        <h3 className="stats-section-title">👥 Сотрудники</h3>
        <div className="stats-grid">
          <div className={`stat-card stat-card-success ${compact ? 'compact' : ''}`}>
            <div className="stat-number">{stats.employees.active}</div>
            <div className="stat-label">Активных</div>
          </div>
          <div className={`stat-card stat-card-danger ${compact ? 'compact' : ''}`}>
            <div className="stat-number">{stats.employees.inactive}</div>
            <div className="stat-label">Неактивных</div>
          </div>
          <div className={`stat-card stat-card-warning ${compact ? 'compact' : ''}`}>
            <div className="stat-number">{stats.employees.inactive_with_equipment}</div>
            <div className="stat-label">⚠️ Неактивных с оборудованием</div>
          </div>
        </div>
      </div>

      {/* Оборудование */}
      <div className="stats-section">
        <h3 className="stats-section-title">💻 Оборудование</h3>
        <div className="stats-grid">
          <div className={`stat-card stat-card-primary ${compact ? 'compact' : ''}`}>
            <div className="stat-number">{stats.devices.total}</div>
            <div className="stat-label">Всего</div>
          </div>
          <div className={`stat-card stat-card-info ${compact ? 'compact' : ''}`}>
            <div className="stat-number">{stats.devices.assigned}</div>
            <div className="stat-label">Закреплено</div>
          </div>
          <div className={`stat-card stat-card-secondary ${compact ? 'compact' : ''}`}>
            <div className="stat-number">{stats.devices.in_stock}</div>
            <div className="stat-label">На складе</div>
          </div>
          <div className={`stat-card stat-card-danger ${compact ? 'compact' : ''}`}>
            <div className="stat-number">{stats.devices.at_inactive_employees}</div>
            <div className="stat-label">⚠️ У неактивных</div>
          </div>
        </div>
      </div>

      {/* По периодам */}
      <div className="stats-section">
        <h3 className="stats-section-title">📅 По периодам</h3>
        <div className="stats-grid">
          <div className="stat-card">
            <div className="stat-number">{stats.devices.this_month}</div>
            <div className="stat-label">За месяц</div>
          </div>
          <div className="stat-card">
            <div className="stat-number">{stats.devices.this_year}</div>
            <div className="stat-label">За год</div>
          </div>
        </div>
      </div>

      {/* По типам */}
      {stats.devices_by_type && stats.devices_by_type.length > 0 && (
        <div className="stats-section">
          <h3 className="stats-section-title">📊 По типам</h3>
          <div className="stats-list">
            {stats.devices_by_type.map((item, index) => (
              <div key={index} className="stats-list-item">
                <span className="stats-list-label">{item.device_type}</span>
                <span className="stats-list-value">{item.count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* По локациям */}
      {stats.devices_by_location && stats.devices_by_location.length > 0 && (
        <div className="stats-section">
          <h3 className="stats-section-title">📍 По локациям (Топ-10)</h3>
          <div className="stats-list">
            {stats.devices_by_location.map((item, index) => (
              <div key={index} className="stats-list-item">
                <span className="stats-list-label">
                  {item.location__city}, {item.location__building}
                </span>
                <span className="stats-list-value">{item.count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Топ МОЛов */}
      {stats.top_mols && stats.top_mols.length > 0 && (
        <div className="stats-section">
          <h3 className="stats-section-title">👤 Топ МОЛов</h3>
          <div className="stats-list">
            {stats.top_mols.map((item, index) => (
              <div key={index} className="stats-list-item">
                <span className="stats-list-label">
                  {item.mol__last_name} {item.mol__first_name} ({item.mol__tab_number})
                </span>
                <span className="stats-list-value">{item.count}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default DashboardStats;
