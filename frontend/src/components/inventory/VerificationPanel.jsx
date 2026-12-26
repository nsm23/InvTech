import React, { useState, useEffect } from 'react';
import { getSelfAuditResults, verifySelfAudit, rejectSelfAudit } from '../../services/inventory';
import { formatDateTime } from '../../utils/format';

const VerificationPanel = () => {
  const [results, setResults] = useState([]);
  const [filter, setFilter] = useState('PENDING');
  const [query, setQuery] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [rejectTarget, setRejectTarget] = useState(null);
  const [rejectReason, setRejectReason] = useState('');
  const [zoomPhoto, setZoomPhoto] = useState(null);

  useEffect(() => { load(); }, [filter, search]);

  const load = async () => {
    setLoading(true);
    try {
      // Поиск идёт по всем статусам, фильтр статуса — только без поиска
      const params = {};
      if (search) params.search = search;
      else if (filter) params.status = filter;
      const data = await getSelfAuditResults(params);
      setResults(data.results || data);
    } catch (err) {
      console.error('Ошибка загрузки:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (id) => {
    try {
      await verifySelfAudit(id);
      load();
    } catch (err) {
      alert(err.response?.data?.error || 'Ошибка');
    }
  };

  const handleReject = async () => {
    if (!rejectReason.trim()) { alert('Укажите причину отклонения'); return; }
    try {
      await rejectSelfAudit(rejectTarget.id, rejectReason);
      setRejectTarget(null);
      setRejectReason('');
      load();
    } catch (err) {
      alert(err.response?.data?.error || 'Ошибка');
    }
  };

  const statusLabel = (s) => ({
    PENDING: '🕐 Ожидает', VERIFIED: '✅ Учтено', REJECTED: '❌ Не учтено', EXPIRED: '⚪ Просрочено',
  }[s] || s);

  return (
    <div className="verification-panel">
      {/* Поиск по всем статусам */}
      <div className="verification-search">
        <input
          type="text" className="form-control"
          placeholder="Поиск: наименование, серийный, инвентарный, сотрудник, табельный"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') setSearch(query.trim()); }}
        />
        <button className="btn btn-small btn-primary" onClick={() => setSearch(query.trim())}>
          🔍 Найти
        </button>
        {search && (
          <button className="btn btn-small btn-secondary" onClick={() => { setQuery(''); setSearch(''); }}>
            ✕ Сброс
          </button>
        )}
      </div>
      {search && <p className="form-text" style={{ textAlign: 'center', marginBottom: '0.75rem' }}>Ищем «{search}» по всем статусам</p>}

      {/* Фильтры */}
      <div className="filters" style={{ marginBottom: '1.5rem' }}>
        {[['PENDING', '🕐 Ожидают'], ['VERIFIED', '✅ Учтено'], ['REJECTED', '❌ Не учтено'], ['', 'Все']].map(([val, label]) => (
          <button
            key={val}
            className={`filter-btn ${filter === val ? 'active' : ''}`}
            onClick={() => setFilter(val)}
          >
            {label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="loading-container"><div className="spinner"></div><p>Загрузка...</p></div>
      ) : results.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">✅</div>
          <h3>Нет результатов</h3>
          <p>Сотрудники ещё не отправляли фото</p>
        </div>
      ) : (
        <div className="verification-list">
          {results.map(r => (
            <div key={r.id} className="verification-card">
              <div className="verification-info">
                <h3>{r.device_name}</h3>
                <p className="form-text">SN: {r.serial_number}{r.inventory_number ? ` | INV: {r.inventory_number}` : ''}</p>
                <p>👤 {r.employee_name}</p>
                <p className="form-text">Отправлено: {formatDateTime(r.submitted_at)}</p>
                <span className={`status-badge ${r.status === 'VERIFIED' ? 'active' : 'inactive'}`}>
                  {statusLabel(r.status)}
                </span>
                {r.rejection_reason && <p className="rejection-reason">Причина: {r.rejection_reason}</p>}
              </div>

              {/* Фото */}
              <div className="verification-photos">
                {r.photos?.map(p => (
                  <img
                    key={p.id}
                    src={p.photo}
                    alt="фото"
                    onClick={() => setZoomPhoto(p.photo)}
                    title="Клик — увеличить"
                  />
                ))}
                {(!r.photos || r.photos.length === 0) && <span className="form-text">Нет фото</span>}
              </div>

              {/* Действия */}
              {r.status === 'PENDING' && (
                <div className="verification-actions">
                  <button className="btn btn-small btn-success" onClick={() => handleVerify(r.id)}>
                    ✅ Учтено
                  </button>
                  <button className="btn btn-small btn-danger" onClick={() => setRejectTarget(r)}>
                    ❌ Не учтено
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Модалка отклонения */}
      {rejectTarget && (
        <div className="modal-overlay" onClick={() => setRejectTarget(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>❌ Не учтено — {rejectTarget.device_name}</h2>
              <button className="btn-close" onClick={() => setRejectTarget(null)}>✕</button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>Причина отклонения * <span className="required">(обязательно)</span></label>
                <textarea
                  className="form-control" rows="3" autoFocus
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Например: фото не соответствуют оборудованию, нечитаемый серийник..."
                />
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={() => setRejectTarget(null)}>Отмена</button>
              <button className="btn btn-danger" onClick={handleReject}>Отклонить</button>
            </div>
          </div>
        </div>
      )}

      {/* Зум фото */}
      {zoomPhoto && (
        <div className="modal-overlay" onClick={() => setZoomPhoto(null)}>
          <img src={zoomPhoto} alt="фото крупно" className="photo-zoom" onClick={(e) => e.stopPropagation()} />
        </div>
      )}
    </div>
  );
};

export default VerificationPanel;
