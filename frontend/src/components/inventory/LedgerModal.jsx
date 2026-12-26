import React, { useState, useEffect } from 'react';
import { useAuth } from '../../hooks/useAuth';
import {
  getLedgers, uploadLedger, downloadLedgerTemplate, getLedgerItems, getLedgerSummary,
  exportReconciliation,
} from '../../services/inventory';

const FILTERS = [
  ['', 'Все'],
  ['missing', '🔴 Недостача'],
  ['extra', '🟡 Излишки'],
  ['not_in_db', '⚪ Не в базе'],
  ['scanned', '✅ Отсканировано'],
];

const LedgerModal = ({ campaign, onClose }) => {
  const { user } = useAuth();
  const canManage = user?.roles?.includes('ADMIN') || user?.roles?.includes('AUDITOR');
  const [ledgers, setLedgers] = useState([]);
  const [selected, setSelected] = useState(null);
  const [summary, setSummary] = useState(null);
  const [filter, setFilter] = useState('');
  const [page, setPage] = useState(1);
  const [items, setItems] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);

  const loadLedgers = async () => {
    try {
      const d = await getLedgers(campaign.id);
      const list = d.results || d;
      setLedgers(list);
      setSelected((cur) => cur || (list[0]?.id ?? null));
    } catch {
      setLedgers([]);
    }
  };

  useEffect(() => { loadLedgers(); }, []);

  // Пока парсится в фоне — обновляем статусы каждые 3 сек
  useEffect(() => {
    if (!ledgers.some((l) => l.status === 'PARSING')) return;
    const t = setInterval(loadLedgers, 3000);
    return () => clearInterval(t);
  }, [ledgers]);

  useEffect(() => {
    if (!selected) return;
    getLedgerSummary(selected).then(setSummary).catch(() => setSummary(null));
  }, [selected, ledgers]);

  useEffect(() => {
    if (!selected) return;
    getLedgerItems(selected, { filter, page }).then(setItems).catch(() => setItems(null));
  }, [selected, filter, page]);

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const led = await uploadLedger(campaign.id, file);
      setSelected(led.id);
      setPage(1);
      loadLedgers();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка загрузки');
    } finally {
      setUploading(false);
    }
  };

  const current = ledgers.find((l) => l.id === selected);
  const pages = items ? Math.max(1, Math.ceil(items.count / 50)) : 1;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>📊 Ведомость — {campaign.name}</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body ledger-items-body">
          <div className="ledger-actions">
            <button className="btn btn-small btn-secondary" onClick={() => downloadLedgerTemplate()}>
              📥 Шаблон
            </button>
            <button className="btn btn-small btn-success" onClick={() => exportReconciliation(campaign.id)}>
              📥 Сличительная ведомость
            </button>
            {canManage && (
              <label className="btn btn-small btn-success ledger-upload-label">
                {uploading ? '⏳ Загрузка...' : '📤 Загрузить ведомость'}
                <input type="file" accept=".xlsx,.xls" hidden onChange={handleUpload} disabled={uploading} />
              </label>
            )}
            {ledgers.length > 1 && (
              <select
                className="form-control" style={{ width: 'auto' }}
                value={selected || ''}
                onChange={(e) => { setSelected(Number(e.target.value)); setPage(1); }}
              >
                {ledgers.map((l) => (
                  <option key={l.id} value={l.id}>
                    {new Date(l.uploaded_at).toLocaleString('ru-RU')} — {l.status}
                  </option>
                ))}
              </select>
            )}
          </div>

          {error && <div className="alert alert-error">{error}</div>}
          {!current && (
            <p className="form-text">Ведомость не загружена. Скачайте шаблон, заполните и загрузите файл.</p>
          )}
          {current && current.status === 'PARSING' && (
            <p className="password-age">⏳ Парсится в фоне... статус обновится автоматически.</p>
          )}
          {current && current.status === 'ERROR' && (
            <div className="alert alert-error">❌ {current.error}</div>
          )}

          {current && current.status === 'READY' && summary && (
            <>
              <div className="stats-grid" style={{ marginBottom: '1rem' }}>
                <div className="stat-tile"><span className="stat-value">{summary.total}</span><span className="stat-label">Всего позиций</span></div>
                <div className="stat-tile"><span className="stat-value">{summary.scanned}</span><span className="stat-label">Отсканировано</span></div>
                <div className="stat-tile"><span className="stat-value">{summary.missing}</span><span className="stat-label">🔴 Недостача</span></div>
                <div className="stat-tile"><span className="stat-value">{summary.extra}</span><span className="stat-label">🟡 Излишки</span></div>
                <div className="stat-tile"><span className="stat-value">{summary.not_in_db}</span><span className="stat-label">⚪ Не в базе</span></div>
              </div>

              <div className="filters" style={{ marginBottom: '0.75rem' }}>
                {FILTERS.map(([val, label]) => (
                  <button
                    key={val}
                    className={`filter-btn ${filter === val ? 'active' : ''}`}
                    onClick={() => { setFilter(val); setPage(1); }}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <table className="ledger-table">
                {filter === 'extra' ? (
                  <>
                    <thead>
                      <tr><th>Наименование</th><th>Серийный</th><th>Инвентарный</th><th>Кто сканировал</th></tr>
                    </thead>
                    <tbody>
                      {items?.results?.map((r) => (
                        <tr key={r.id}>
                          <td>{r.device_name || r.serial_number}</td>
                          <td>{r.serial_number}</td>
                          <td>{r.inventory_number}</td>
                          <td>{r.scanned_by_name}</td>
                        </tr>
                      ))}
                    </tbody>
                  </>
                ) : (
                  <>
                    <thead>
                      <tr><th>Наименование</th><th>Серийный</th><th>Инвентарный</th><th>МОЛ</th><th>Пользователь</th><th>В базе</th><th>Отскан</th></tr>
                    </thead>
                    <tbody>
                      {items?.results?.map((r) => (
                        <tr key={r.id}>
                          <td>{r.device_name}</td>
                          <td>{r.serial_number}</td>
                          <td>{r.inventory_number}</td>
                          <td>{r.mol_name}</td>
                          <td>{r.employee_name}</td>
                          <td>{r.matched ? '✅' : '❌'}</td>
                          <td>{r.scanned ? '✅' : '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </>
                )}
              </table>

              <div className="ledger-pagination">
                <button className="btn btn-small btn-secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>← Назад</button>
                <span className="form-text">стр. {page} из {pages} (всего {items?.count ?? 0})</span>
                <button className="btn btn-small btn-secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Вперёд →</button>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default LedgerModal;
