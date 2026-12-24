import React, { useEffect, useState } from 'react';
import { getDashboardStats } from '../../services/dashboard';

const DashboardStats = () => {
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
    <div className="dashboard-stats-compact">
      {/* Оборудование */}
      <div className="stats-section">
        <h3 className="stats-section-title">💻 Оборудование</h3>
        <div className="stats-grid-horizontal">
          <div className="stat-card stat-card-primary">
            <div className="stat-number">{stats.devices.total}</div>
            <div className="stat-label">Всего</div>
          </div>
          <div className="stat-card stat-card-info">
            <div className="stat-number">{stats.devices.assigned}</div>
            <div className="stat-label">Закреплено</div>
          </div>
          <div className="stat-card stat-card-secondary">
            <div className="stat-number">{stats.devices.in_stock}</div>
            <div className="stat-label">На складе</div>
          </div>
          <div className="stat-card stat-card-danger">
            <div className="stat-number">{stats.devices.at_inactive_employees}</div>
            <div className="stat-label">⚠️ У неактивных</div>
          </div>
        </div>
      </div>

      {/* Документы */}
      <div className="stats-section">
        <h3 className="stats-section-title">📄 Документы</h3>
        <div className="stats-grid-horizontal">
          <div className="stat-card stat-card-primary">
            <div className="stat-number">{stats.documents.total}</div>
            <div className="stat-label">Всего</div>
          </div>
          <div className="stat-card stat-card-warning">
            <div className="stat-number">{stats.documents.pending}</div>
            <div className="stat-label">На подписании</div>
          </div>
          <div className="stat-card stat-card-success">
            <div className="stat-number">{stats.documents.completed}</div>
            <div className="stat-label">Подписаны</div>
          </div>
          <div className="stat-card stat-card-danger">
            <div className="stat-number">{stats.documents.overdue}</div>
            <div className="stat-label">⚠️ Просрочены</div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DashboardStats;
