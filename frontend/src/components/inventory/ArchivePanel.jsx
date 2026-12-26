import React, { useState, useEffect } from 'react';
import { getCampaigns, getCommissions, getShifts, exportShift, exportCampaign, exportReconciliation } from '../../services/inventory';
import LedgerModal from './LedgerModal';
import { formatDateTime } from '../../utils/format';

const ArchivePanel = () => {
  const [campaigns, setCampaigns] = useState([]);
  const [expanded, setExpanded] = useState(null); // id раскрытой кампании
  const [commissions, setCommissions] = useState([]);
  const [shiftsByCommission, setShiftsByCommission] = useState({});
  const [ledgerCampaign, setLedgerCampaign] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => { load(); }, []);

  const load = async () => {
    setLoading(true);
    try {
      const data = await getCampaigns();
      setCampaigns((data.results || data).filter(c => c.status === 'COMPLETED'));
    } catch (err) {
      console.error('Ошибка загрузки архива:', err);
    } finally {
      setLoading(false);
    }
  };

  const toggleCampaign = async (id) => {
    if (expanded === id) {
      setExpanded(null);
      return;
    }
    setExpanded(id);
    try {
      const data = await getCommissions();
      setCommissions((data.results || data).filter(c => c.campaign === id));
    } catch (err) {
      console.error('Ошибка загрузки комиссий:', err);
    }
  };

  const loadShifts = async (commissionId) => {
    if (shiftsByCommission[commissionId]) return;
    try {
      const data = await getShifts({ commission: commissionId });
      setShiftsByCommission(prev => ({ ...prev, [commissionId]: data.results || data }));
    } catch (err) {
      console.error('Ошибка загрузки смен:', err);
    }
  };

  // Группировка по годам
  const byYear = {};
  campaigns.forEach(c => {
    const y = c.year;
    if (!byYear[y]) byYear[y] = [];
    byYear[y].push(c);
  });
  const years = Object.keys(byYear).sort((a, b) => b - a);

  if (loading) {
    return <div className="loading-container"><div className="spinner"></div><p>Загрузка архива...</p></div>;
  }

  if (campaigns.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-icon">📁</div>
        <h3>Архив пуст</h3>
        <p>Завершённые инвентаризации появятся здесь</p>
      </div>
    );
  }

  return (
    <div className="archive-panel">
      {years.map(year => (
        <div key={year} className="archive-year">
          <h3>📅 {year} год</h3>
          {byYear[year].map(campaign => (
            <div key={campaign.id} className="archive-campaign">
              <div className="archive-campaign-header" onClick={() => toggleCampaign(campaign.id)}>
                <div>
                  <strong>{campaign.name}</strong>
                  <span className="archive-dates"> ({campaign.start_date} — {campaign.end_date})</span>
                  <span className="archive-count"> · комиссий: {campaign.commissions_count}</span>
                </div>
                <span className="archive-actions">
                  <button
                    className="btn btn-small btn-secondary"
                    onClick={(e) => { e.stopPropagation(); setLedgerCampaign(campaign); }}
                  >
                    📊 Ведомость
                  </button>
                  <button
                    className="btn btn-small btn-success"
                    onClick={(e) => { e.stopPropagation(); exportReconciliation(campaign.id); }}
                  >
                    📥 Сличительная
                  </button>
                  <button
                    className="btn btn-small btn-primary"
                    onClick={(e) => { e.stopPropagation(); exportCampaign(campaign.id); }}
                  >
                    📥 Выгрузка аудитора
                  </button>
                  <button className="btn btn-small btn-secondary">
                    {expanded === campaign.id ? '🔼 Свернуть' : '🔽 Раскрыть'}
                  </button>
                </span>
              </div>

              {expanded === campaign.id && (
                <div className="archive-commissions">
                  {commissions.length === 0 && <p className="form-text">Комиссий не было</p>}
                  {commissions.map(commission => (
                    <div key={commission.id} className="archive-commission">
                      <div className="archive-commission-header" onClick={() => loadShifts(commission.id)}>
                        <span>👥 {commission.name} — председатель: {commission.chairman_name || '—'}</span>
                        <span className="form-text">участников: {commission.members_count}</span>
                      </div>
                      {shiftsByCommission[commission.id] && (
                        <table className="scan-results-table archive-shifts">
                          <thead>
                            <tr>
                              <th>Смена открыта</th>
                              <th>Проверяющий</th>
                              <th>Сканов</th>
                              <th>Выгрузка</th>
                            </tr>
                          </thead>
                          <tbody>
                            {shiftsByCommission[commission.id].map(shift => (
                              <tr key={shift.id}>
                                <td>{formatDateTime(shift.opened_at)}</td>
                                <td>{shift.opened_by_name || '—'}</td>
                                <td>{shift.scan_count}</td>
                                <td>
                                  <button className="btn btn-small btn-primary" onClick={() => exportShift(shift.id)}>
                                    📥 Excel
                                  </button>
                                </td>
                              </tr>
                            ))}
                            {shiftsByCommission[commission.id].length === 0 && (
                              <tr><td colSpan="4" className="empty-row">Смен не было</td></tr>
                            )}
                          </tbody>
                        </table>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      ))}

      {ledgerCampaign && (
        <LedgerModal campaign={ledgerCampaign} onClose={() => setLedgerCampaign(null)} />
      )}
    </div>
  );
};

export default ArchivePanel;
