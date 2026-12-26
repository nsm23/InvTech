import React, { useEffect, useState } from 'react';
import { useAuth } from '../hooks/useAuth';
import { getDismissals, createDismissal, updateDismissalStatus } from '../services/dismissals';
import Header from '../components/layout/Header';
import '../styles/dismissals.css';

const DismissalsPage = () => {
  const { user, logout } = useAuth();
  const [dismissals, setDismissals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState('all');

  useEffect(() => {
    loadDismissals();
  }, [filter]);

  const loadDismissals = async () => {
    setLoading(true);
    try {
      const params = filter !== 'all' ? { status: filter } : {};
      const data = await getDismissals(params);
      setDismissals(data.results || data);
    } catch (err) {
      setError(err.message || 'Ошибка загрузки');
    } finally {
      setLoading(false);
    }
  };

  const getStatusBadge = (status) => {
    const badges = {
      PENDING: '⏳ Ожидает сдачи',
      NOT_RETURNED: '❌ Не сдано',
      RETURNED_TO_PVH: '✅ Сдан на ПВХ',
      TECHNICAL_DISMISSAL: '🔧 Техническое увольнение',
      CANCELLED: '🚫 Отмена',
    };
    return badges[status] || status;
  };

  const getStatusClass = (status) => {
    const classes = {
      PENDING: 'status-pending',
      NOT_RETURNED: 'status-danger',
      RETURNED_TO_PVH: 'status-success',
      TECHNICAL_DISMISSAL: 'status-info',
      CANCELLED: 'status-secondary',
    };
    return classes[status] || '';
  };

  if (loading) {
    return (
      <div>
        <Header />
        <div className="loading-container">
          <div className="spinner"></div>
          <p>Загрузка...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="dashboard">
      <Header active="dismissals" />

      <main className="container dismissals-page">
        <div className="page-header">
          <h1>👋 Увольнения</h1>
          <div className="header-actions">
            <div className="filters">
              <button
                className={`filter-btn ${filter === 'all' ? 'active' : ''}`}
                onClick={() => setFilter('all')}
              >
                Все
              </button>
              <button
                className={`filter-btn ${filter === 'PENDING' ? 'active' : ''}`}
                onClick={() => setFilter('PENDING')}
              >
                ⏳ Ожидают
              </button>
              <button
                className={`filter-btn ${filter === 'NOT_RETURNED' ? 'active' : ''}`}
                onClick={() => setFilter('NOT_RETURNED')}
              >
                ❌ Не сдано
              </button>
              <button
                className={`filter-btn ${filter === 'RETURNED_TO_PVH' ? 'active' : ''}`}
                onClick={() => setFilter('RETURNED_TO_PVH')}
              >
                ✅ Сдано
              </button>
            </div>
            <button className="btn btn-small btn-primary" onClick={() => alert('Форма создания — в разработке!')}>
              ➕ Добавить запись
            </button>
          </div>
        </div>

        {error && (
          <div className="alert alert-error">{error}</div>
        )}

        {dismissals.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">👋</div>
            <h3>Нет увольнений</h3>
            <p>Список увольняющихся сотрудников пуст</p>
          </div>
        ) : (
          <div className="dismissals-table-wrapper">
            <table className="dismissals-table">
              <thead>
                <tr>
                  <th>Сотрудник</th>
                  <th>Таб. номер</th>
                  <th>Дата увольнения</th>
                  <th>№ заявления</th>
                  <th>Статус</th>
                  <th>Оборудование</th>
                  <th>МОЛ</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {dismissals.map((dismissal) => (
                  <tr key={dismissal.id} className={dismissal.is_overdue ? 'overdue' : ''}>
                    <td className="employee-name">{dismissal.employee_name}</td>
                    <td className="code-cell">{dismissal.employee_tab}</td>
                    <td>{new Date(dismissal.dismissal_date).toLocaleDateString('ru-RU')}</td>
                    <td>
                      {dismissal.application_link ? (
                        <a href={dismissal.application_link} target="_blank" rel="noopener noreferrer">
                          {dismissal.application_number || '—'}
                        </a>
                      ) : (
                        dismissal.application_number || '—'
                      )}
                    </td>
                    <td>
                      <span className={`status-badge ${getStatusClass(dismissal.status)}`}>
                        {getStatusBadge(dismissal.status)}
                      </span>
                      {dismissal.is_overdue && (
                        <div className="overdue-badge">
                          ⚠️ Просрочено на {Math.abs(dismissal.days_until_dismissal)} дн.
                        </div>
                      )}
                    </td>
                    <td className="equipment-count">
                      {dismissal.equipment_count > 0 ? (
                        <span className="equipment-badge">{dismissal.equipment_count} шт.</span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td>{dismissal.mol_name || '—'}</td>
                    <td className="actions">
                      <button className="btn btn-small btn-primary" title="Посмотреть оборудование">
                        👁️
                      </button>
                      <button className="btn btn-small btn-secondary" title="Создать акт возврата">
                        📄
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  );
};

export default DismissalsPage;
