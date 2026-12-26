import React, { useState, useEffect } from 'react';
import { getCampaigns, startCampaign, finishCampaign, exportCampaign } from '../../services/inventory';
import LedgerModal from './LedgerModal';

const CampaignPanel = ({ canManage, onCampaignChange }) => {
  const [campaigns, setCampaigns] = useState([]);
  const [showStart, setShowStart] = useState(false);
  const [showLedger, setShowLedger] = useState(false);
  const [form, setForm] = useState({ name: '', start_date: '', end_date: '' });
  const [loading, setLoading] = useState(false);

  useEffect(() => { load(); }, []);

  const load = async () => {
    try {
      const data = await getCampaigns();
      setCampaigns(data.results || data);
    } catch (err) {
      console.error('Ошибка загрузки кампаний:', err);
    }
  };

  const active = campaigns.find(c => c.status === 'ACTIVE');

  const handleStart = async (e) => {
    e.preventDefault();
    if (!form.name || !form.start_date || !form.end_date) {
      alert('Заполните название и обе даты');
      return;
    }
    setLoading(true);
    try {
      await startCampaign(form);
      setShowStart(false);
      setForm({ name: '', start_date: '', end_date: '' });
      load();
      onCampaignChange?.();
    } catch (err) {
      alert('Ошибка запуска инвентаризации');
    } finally {
      setLoading(false);
    }
  };

  const handleFinish = async () => {
    if (!window.confirm(
      'Закончить инвентаризацию?\n\nВсе комиссии будут деактивированы, смены закрыты, данные уйдут в архив.\nСличительная ведомость по ненайденному оборудованию сформируется автоматически.'
    )) return;
    try {
      const res = await finishCampaign(active.id);
      alert(`✅ Инвентаризация завершена! Комиссий в архиве: ${res.commissions_archived}`);
      load();
      onCampaignChange?.();
    } catch (err) {
      alert(err.response?.data?.error || 'Ошибка завершения');
    }
  };

  return (
    <div className="campaign-panel">
      {/* Активная кампания */}
      {active ? (
        <div className="campaign-active">
          <div className="campaign-info">
            <h3>🟢 {active.name}</h3>
            <p>
              📅 {active.start_date} — {active.end_date}
              {' | '}Комиссий: <strong>{active.commissions_count}</strong>
            </p>
          </div>
          <div className="campaign-actions">
            <span className={`days-left ${active.days_left < 0 ? 'overdue' : active.days_left <= 3 ? 'soon' : ''}`}>
              {active.days_left < 0
                ? `⚠️ Просрочено на ${Math.abs(active.days_left)} дн.`
                : `⏳ Осталось ${active.days_left} дн.`}
            </span>
            {canManage && (
              <>
                <button className="btn btn-small btn-secondary" onClick={() => setShowLedger(true)}>
                  📊 Ведомость
                </button>
                <button className="btn btn-small btn-secondary" onClick={() => exportCampaign(active.id)}>
                  📥 Выгрузка для аудитора
                </button>
                <button className="btn btn-danger" onClick={handleFinish}>
                  🏁 Закончить инвентаризацию
                </button>
              </>
            )}
          </div>
        </div>
      ) : (
        canManage && (
          <div className="campaign-none">
            <p>Инвентаризация не проводится</p>
            <button className="btn btn-primary" onClick={() => setShowStart(true)}>
              🚀 Начать инвентаризацию
            </button>
          </div>
        )
      )}

      {/* Архив перенесён в отдельную вкладку "📁 Архив" */}

      {showLedger && active && (
        <LedgerModal campaign={active} onClose={() => setShowLedger(false)} />
      )}

      {/* Модалка запуска */}
      {showStart && (
        <div className="modal-overlay" onClick={() => setShowStart(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>🚀 Начать инвентаризацию</h2>
              <button className="btn-close" onClick={() => setShowStart(false)}>✕</button>
            </div>
            <form onSubmit={handleStart}>
              <div className="modal-body">
                <div className="form-group">
                  <label>Название *</label>
                  <input
                    type="text" className="form-control" required
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    placeholder="Инвентаризация 2026"
                  />
                </div>
                <div className="form-group">
                  <label>Дата начала *</label>
                  <input
                    type="date" className="form-control" required
                    value={form.start_date}
                    onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Дата окончания *</label>
                  <input
                    type="date" className="form-control" required
                    value={form.end_date}
                    onChange={(e) => setForm({ ...form, end_date: e.target.value })}
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowStart(false)}>Отмена</button>
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {loading ? 'Запуск...' : '🚀 Начать'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default CampaignPanel;
