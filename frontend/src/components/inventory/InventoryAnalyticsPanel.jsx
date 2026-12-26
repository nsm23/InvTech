import React, { useState, useEffect } from 'react';
import { getCampaigns, getInventoryStats, getInventoryStatsUsers, exportInventoryStats } from '../../services/inventory';
import '../../styles/analytics.css';

const StatsTable = ({ headers, rows }) => (
  <div className="ledger-items-body">
    <table className="ledger-table">
      <thead>
        <tr>{headers.map((h) => <th key={h}>{h}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>
        ))}
        {rows.length === 0 && <tr><td colSpan={headers.length}>Нет данных</td></tr>}
      </tbody>
    </table>
  </div>
);

const Section = ({ title, children, open }) => (
  <details className="analytics-card" open={open}>
    <summary className="analytics-summary">{title}</summary>
    {children}
  </details>
);

const InventoryAnalyticsPanel = () => {
  const [campaigns, setCampaigns] = useState([]);
  const [campaignId, setCampaignId] = useState(null);
  const [department, setDepartment] = useState('');
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(false);
  const [missingSummary, setMissingSummary] = useState(null);
  const [users, setUsers] = useState(null);
  const [usersPage, setUsersPage] = useState(1);
  const [usersQuery, setUsersQuery] = useState('');
  const [usersSearch, setUsersSearch] = useState('');

  useEffect(() => {
    getCampaigns().then((d) => {
      const list = d.results || d;
      setCampaigns(list);
      const active = list.find((c) => c.status === 'ACTIVE') || list[0];
      if (active) setCampaignId(active.id);
    }).catch(() => setCampaigns([]));
  }, []);

  useEffect(() => {
    if (!campaignId) return;
    setLoading(true);
    getInventoryStats(campaignId, department ? { department } : {})
      .then(setStats)
      .catch(() => setStats(null))
      .finally(() => setLoading(false));
    getInventoryStatsUsers(campaignId, department ? { department } : {})
      .then(setMissingSummary)
      .catch(() => setMissingSummary(null));
  }, [campaignId, department]);

  useEffect(() => {
    if (!campaignId || !usersSearch) {
      setUsers(null);
      return;
    }
    const params = { page: usersPage, search: usersSearch };
    if (department) params.department = department;
    getInventoryStatsUsers(campaignId, params).then(setUsers).catch(() => setUsers(null));
  }, [campaignId, department, usersPage, usersSearch]);

  if (!campaignId) {
    return <p className="form-text">Кампаний инвентаризации пока нет.</p>;
  }

  const o = stats?.overall;

  return (
    <div className="inventory-analytics">
      <div className="ledger-actions" style={{ marginBottom: '1rem' }}>
        <select
          className="form-control" style={{ width: 'auto' }}
          value={campaignId}
          onChange={(e) => { setCampaignId(Number(e.target.value)); setDepartment(''); setUsersPage(1); }}
        >
          {campaigns.map((c) => (
            <option key={c.id} value={c.id}>{c.name} ({c.status === 'ACTIVE' ? 'идёт' : 'архив'})</option>
          ))}
        </select>
        <select
          className="form-control" style={{ width: 'auto' }}
          value={department}
          onChange={(e) => { setDepartment(e.target.value); setUsersPage(1); }}
        >
          <option value="">Все департаменты</option>
          {(stats?.by_department || []).map((d) => (
            <option key={d.name} value={d.name}>{d.name}</option>
          ))}
        </select>
        <button
          className="btn btn-small btn-primary"
          onClick={() => exportInventoryStats(campaignId, department ? { department } : {})}
        >
          📥 Выгрузить в Excel
        </button>
        {loading && <span className="form-text">⏳ Считаю...</span>}
      </div>

      {o && (
        <div className="stats-grid" style={{ marginBottom: '1.5rem' }}>
          <div className="stat-tile"><span className="stat-value">{o.ledger_total}</span><span className="stat-label">Всего в ведомости</span></div>
          <div className="stat-tile"><span className="stat-value">{o.scanned_total}</span><span className="stat-label">Отсканировано</span></div>
          <div className="stat-tile"><span className="stat-value">{o.scanned_today}</span><span className="stat-label">За сегодня</span></div>
          <div className="stat-tile"><span className="stat-value">{o.found_db}</span><span className="stat-label">Найдено в базе</span></div>
          <div className="stat-tile"><span className="stat-value">{o.in_ledger}</span><span className="stat-label">Совпало с ведомостью</span></div>
          <div className="stat-tile"><span className="stat-value">{o.missing}</span><span className="stat-label">🔴 Не предъявлено</span></div>
          <div className="stat-tile"><span className="stat-value">{o.extra}</span><span className="stat-label">🟡 Излишки</span></div>
        </div>
      )}

      {stats && (
        <div className="analytics-sections">
          <Section title="📅 По дням" open>
            <StatsTable headers={['Дата', 'Отсканировано', 'Найдено в базе']}
              rows={stats.by_day.map((r) => [r.date, r.scanned, r.found])} />
          </Section>
          <Section title="📍 По локациям">
            <StatsTable headers={['Локация', 'Отсканировано', 'Найдено']}
              rows={stats.by_location.map((r) => [r.location, r.scanned, r.found])} />
          </Section>
          <Section title="👥 По комиссиям">
            <StatsTable headers={['Комиссия', 'Отсканировано', 'Найдено', 'В ведомости']}
              rows={stats.by_commission.map((r) => [r.commission, r.scanned, r.found, r.in_ledger])} />
          </Section>
          <Section title="🧑‍💼 По МОЛ (числится / предъявлено)">
            <StatsTable headers={['МОЛ', 'Табельный', 'Числится', 'Предъявлено', 'Не предъявлено']}
              rows={stats.by_mol.map((r) => [r.name, r.tab, r.total, r.presented, r.missing])} />
          </Section>
          <Section title="💻 По типам оборудования">
            <StatsTable headers={['Тип', 'Числится', 'Предъявлено', 'Не предъявлено']}
              rows={stats.by_type.map((r) => [r.name, r.total, r.presented, r.missing])} />
          </Section>
          <Section title="🏢 По управлениям">
            <StatsTable headers={['Управление', 'Числится', 'Предъявлено', 'Не предъявлено']}
              rows={stats.by_management.map((r) => [r.name, r.total, r.presented, r.missing])} />
          </Section>
          <Section title="🏬 По департаментам">
            <StatsTable headers={['Департамент', 'Управление', 'Числится', 'Предъявлено', 'Не предъявлено']}
              rows={stats.by_department.map((r) => [r.name, r.management, r.total, r.presented, r.missing])} />
          </Section>
          <Section title="🚪 По отделам">
            <StatsTable headers={['Отдел', 'Департамент', 'Числится', 'Предъявлено', 'Не предъявлено']}
              rows={stats.by_division.map((r) => [r.name, r.department, r.total, r.presented, r.missing])} />
          </Section>

          <details className="analytics-card" open>
            <summary className="analytics-summary">
              🙈 Не предъявили: {missingSummary?.users ?? 0} чел. / {missingSummary?.devices ?? 0} устройств
            </summary>
            <div className="verification-search" style={{ margin: '0.75rem 0' }}>
              <input
                type="text" className="form-control"
                placeholder="Фамилия или табельный — посмотреть, что не предъявил сотрудник"
                value={usersQuery}
                onChange={(e) => setUsersQuery(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { setUsersSearch(usersQuery.trim()); setUsersPage(1); } }}
              />
              <button className="btn btn-small btn-primary" onClick={() => { setUsersSearch(usersQuery.trim()); setUsersPage(1); }}>
                🔍 Найти
              </button>
              {usersSearch && (
                <button className="btn btn-small btn-secondary" onClick={() => { setUsersQuery(''); setUsersSearch(''); }}>
                  ✕ Сброс
                </button>
              )}
            </div>
            {usersSearch ? (
              <>
                <StatsTable
                  headers={['Серийный', 'Инвентарный', 'Наименование', 'Пользователь', 'Табельный', 'МОЛ', 'Управление', 'Департамент', 'Отдел']}
                  rows={(users?.results || []).map((r) => [r.serial, r.inventory, r.name, r.user, r.tab, r.mol, r.management, r.department, r.division])}
                />
                <div className="ledger-pagination">
                  <button className="btn btn-small btn-secondary" disabled={usersPage <= 1} onClick={() => setUsersPage(usersPage - 1)}>← Назад</button>
                  <span className="form-text">стр. {users?.page ?? 1} из {users?.pages ?? 1} (всего {users?.count ?? 0})</span>
                  <button className="btn btn-small btn-secondary" disabled={usersPage >= (users?.pages ?? 1)} onClick={() => setUsersPage(usersPage + 1)}>Вперёд →</button>
                </div>
              </>
            ) : (
              <p className="form-text">
                Полный плоский список непредъявленного оборудования (серийники, пользователи, МОЛ, управления,
                департаменты, отделы) — в Excel: строй сводную по управлениям и рассылай должникам.
              </p>
            )}
          </details>
        </div>
      )}
    </div>
  );
};

export default InventoryAnalyticsPanel;
