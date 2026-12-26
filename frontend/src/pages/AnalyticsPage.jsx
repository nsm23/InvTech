import React, { useState, useEffect } from 'react';
import Header from '../components/layout/Header';
import { useAuth } from '../hooks/useAuth';
import { getOverview, getInsights, downloadHistoryTemplate, uploadHistory } from '../services/analytics';
import '../styles/analytics.css';

const SEVERITY_META = {
  critical: { icon: '🔴', cls: 'critical' },
  warning: { icon: '🟡', cls: 'warning' },
  info: { icon: '🔵', cls: 'info' },
};

const BarChart = ({ title, rows, color }) => {
  const max = Math.max(...rows.map((r) => r.count), 1);
  return (
    <div className="analytics-card">
      <h2>{title}</h2>
      <div className="bar-chart">
        {rows.map((r) => (
          <div key={r.code || r.label} className="bar-row">
            <span className="bar-label" title={r.label}>{r.label}</span>
            <div className="bar-track">
              <div className="bar-fill" style={{ width: `${(r.count / max) * 100}%`, background: color }} />
            </div>
            <span className="bar-value">{r.count}</span>
          </div>
        ))}
        {rows.length === 0 && <p className="analytics-sub">Нет данных</p>}
      </div>
    </div>
  );
};

const InsightCard = ({ insight }) => {
  const [open, setOpen] = useState(false);
  const meta = SEVERITY_META[insight.severity] || SEVERITY_META.info;
  return (
    <div className={`insight-card ${meta.cls}`}>
      <div className="insight-head">
        <span className="insight-icon">{meta.icon}</span>
        <div className="insight-titles">
          <h3>{insight.title}</h3>
          <p>{insight.recommendation}</p>
        </div>
        <span className="insight-count">{insight.count}</span>
      </div>
      {insight.items?.length > 0 && (
        <>
          <button className="insight-toggle" onClick={() => setOpen(!open)}>
            {open
              ? '🔼 Скрыть позиции'
              : `🔽 Показать позиции (${insight.items.length}${insight.count > insight.items.length ? ` из ${insight.count}` : ''})`}
          </button>
          {open && (
            <ul className="insight-items">
              {insight.items.map((i) => (
                <li key={i.id}>
                  <strong>{i.name}</strong>
                  <span className="insight-serial">{i.serial_number}</span>
                  {i.extra && <span className="insight-extra">{i.extra}</span>}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
};

const AnalyticsPage = () => {
  const { user } = useAuth();
  const [overview, setOverview] = useState(null);
  const [insights, setInsights] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [historyReport, setHistoryReport] = useState(null);
  const [historyError, setHistoryError] = useState(null);

  const canManage = user?.roles?.includes('ADMIN');

  useEffect(() => {
    load();
  }, []);

  const load = async () => {
    try {
      setOverview(await getOverview());
    } catch {
      setOverview(null);
    }
    try {
      setInsights(await getInsights());
    } catch {
      setInsights([]);
    }
  };

  const handleHistoryUpload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setUploading(true);
    setHistoryError(null);
    setHistoryReport(null);
    try {
      const report = await uploadHistory(file);
      setHistoryReport(report);
      load();
    } catch (err) {
      setHistoryError(err.response?.data?.error || 'Ошибка загрузки истории');
    } finally {
      setUploading(false);
    }
  };

  const statusCount = (code) =>
    overview?.by_status?.find((s) => s.code === code)?.count || 0;

  return (
    <div className="dashboard">
      <Header active="analytics" />
      <main className="container analytics-page">
        <h1 className="page-title">📊 Аналитика</h1>

        <section className="analytics-section">
          <h2>🧠 Умный аналитик</h2>
          <p className="analytics-sub">
            Система сама проверяет базу и подсвечивает риски: сроки эксплуатации, долгие ремонты,
            уволенные с оборудованием и другое. Раскрой заключение — увидишь конкретные позиции.
          </p>
          {insights.length === 0 ? (
            <div className="analytics-card"><p>✅ Рисков не найдено — всё под контролем.</p></div>
          ) : (
            <div className="insights-list">
              {insights.map((i) => <InsightCard key={i.code} insight={i} />)}
            </div>
          )}
        </section>

        {canManage && (
          <section className="analytics-section">
            <div className="analytics-card">
              <h2>📥 Данные для анализа</h2>
              <p className="analytics-sub">
                Загрузите историю прошлых лет: ввод в эксплуатацию, списания, ремонты.
                Аналитик сразу учтёт их в рисках, а позже на этих данных обучится модель.
              </p>
              <div className="history-actions">
                <button className="btn btn-small btn-secondary" onClick={() => downloadHistoryTemplate()}>
                  📥 Шаблон истории
                </button>
                <label className="btn btn-small btn-success history-upload-label">
                  {uploading ? '⏳ Загрузка...' : '📤 Загрузить историю'}
                  <input type="file" accept=".xlsx,.xls" hidden onChange={handleHistoryUpload} disabled={uploading} />
                </label>
              </div>
              {historyReport && (
                <p className="analytics-sub history-report">
                  ✅ Устройств создано: {historyReport.devices_created}, обновлено: {historyReport.devices_updated},
                  ремонтов: {historyReport.repairs_created}
                  {historyReport.errors?.length > 0 && `; ошибок: ${historyReport.errors.length} (${historyReport.errors[0]})`}
                </p>
              )}
              {historyError && <div className="alert alert-error">{historyError}</div>}
            </div>
          </section>
        )}

        {overview && (
          <>
            <div className="analytics-tiles">
              <div className="stat-tile">
                <span className="stat-icon">💻</span>
                <span className="stat-value">{overview.devices_total}</span>
                <span className="stat-label">Активного оборудования</span>
              </div>
              <div className="stat-tile">
                <span className="stat-icon">✅</span>
                <span className="stat-value">{statusCount('ASSIGNED')}</span>
                <span className="stat-label">Закреплено</span>
              </div>
              <div className="stat-tile">
                <span className="stat-icon">🛠️</span>
                <span className="stat-value">{statusCount('REPAIR')}</span>
                <span className="stat-label">В ремонте</span>
              </div>
              <div className="stat-tile">
                <span className="stat-icon">📄</span>
                <span className="stat-value">{overview.documents_total}</span>
                <span className="stat-label">Документов</span>
              </div>
            </div>

            <div className="analytics-grid">
              <BarChart title="Оборудование по статусам" rows={overview.by_status} color="#0033A0" />
              <BarChart title="Оборудование по типам" rows={overview.by_type} color="#0070C0" />
              <BarChart title="Оборудование по регионам" rows={overview.by_region} color="#0094D6" />
              <BarChart title="Документы по статусам" rows={overview.docs_by_status} color="#166534" />
              <div className="analytics-card">
                <h2>Топ МОЛ по оборудованию</h2>
                <table className="analytics-table">
                  <thead>
                    <tr><th>МОЛ</th><th>Табельный</th><th>Устройств</th></tr>
                  </thead>
                  <tbody>
                    {(overview.top_mol || []).map((m) => (
                      <tr key={m.id}>
                        <td>{m.full_name}</td>
                        <td>{m.tab_number}</td>
                        <td>{m.count}</td>
                      </tr>
                    ))}
                    {(overview.top_mol || []).length === 0 && (
                      <tr><td colSpan={3}>Нет данных</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
};

export default AnalyticsPage;
