import React, { useState, useEffect } from 'react';
import Header from '../components/layout/Header';
import DeviceHistory from '../components/device/DeviceHistory';
import DeviceDocumentsModal from '../components/documents/DeviceDocumentsModal';
import DeviceFormModal from '../components/devices/DeviceFormModal';
import StatusModal from '../components/devices/StatusModal';
import { useAuth } from '../hooks/useAuth';
import {
  getDevices, setDeviceArm, getDeviceByArm, downloadDeviceTemplate,
  importDevicesExcel, returnDeviceToPvh,
} from '../services/devices';
import { createDocument } from '../services/documents';
import { TYPES, STATUSES } from '../utils/devices';
import '../styles/inventory.css';
import '../styles/devices.css';

const ImportModal = ({ onClose, onDone }) => {
  const [report, setReport] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      setReport(await importDevicesExcel(file));
      onDone();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка импорта');
    } finally { setLoading(false); }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>📥 Импорт устройств из Excel</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          <div className="ledger-actions">
            <button className="btn btn-small btn-secondary" onClick={() => downloadDeviceTemplate()}>📥 Скачать шаблон</button>
            <label className="btn btn-small btn-success doc-upload-label">
              {loading ? '⏳ Импорт...' : '📤 Загрузить файл'}
              <input type="file" accept=".xlsx,.xls" hidden onChange={handleFile} disabled={loading} />
            </label>
          </div>
          {error && <div className="alert alert-error">{error}</div>}
          {report && (
            <div className="doc-notice">
              ✅ Создано: {report.created}, обновлено: {report.updated}, пропущено: {report.skipped}
              {report.errors?.length > 0 && (
                <ul className="import-errors">{report.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

const DevicesPage = () => {
  const { user } = useAuth();
  const canManage = user?.roles?.includes('ADMIN') || user?.roles?.includes('MOL');
  const [tab, setTab] = useState('list');

  // Список
  const [devices, setDevices] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [fStatus, setFStatus] = useState('');
  const [fType, setFType] = useState('');
  const [formInitial, setFormInitial] = useState(null);
  const [statusDevice, setStatusDevice] = useState(null);
  const [showImport, setShowImport] = useState(false);
  const [historyDevice, setHistoryDevice] = useState(null);
  const [docsDevice, setDocsDevice] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  // АРМ
  const [armQuery, setArmQuery] = useState('');
  const [armNames, setArmNames] = useState([]);
  const [armSelected, setArmSelected] = useState(null);
  const [armDevices, setArmDevices] = useState([]);
  const [scanSerial, setScanSerial] = useState('');
  const [moveTarget, setMoveTarget] = useState(null);
  const [moveArm, setMoveArm] = useState('');
  const [actTarget, setActTarget] = useState(null);
  const [actArm, setActArm] = useState('');

  useEffect(() => { if (tab === 'list') loadList(); }, [tab, page, query, fStatus, fType]);

  const loadList = async () => {
    try {
      const params = { page };
      if (query) params.search = query;
      if (fStatus) params.status = fStatus;
      if (fType) params.device_type = fType;
      const d = await getDevices(params);
      setDevices(d.results || d);
      setCount(d.count ?? (d.results || d).length);
    } catch { setDevices([]); }
  };

  const refresh = () => { loadList(); if (armSelected) loadArm(armSelected); };

  const searchArms = async () => {
    try {
      const d = await getDeviceByArm(armQuery.trim());
      const list = d.results || d;
      const names = [...new Set(list.map((x) => x.arm).filter(Boolean))];
      setArmNames(names);
      setArmSelected(null);
      setArmDevices([]);
    } catch { setArmNames([]); }
  };

  const loadArm = async (name) => {
    setArmSelected(name);
    let all = [];
    let p = 1;
    while (p <= 10) {
      const d = await getDevices({ arm: name, page: p });
      const res = d.results || d;
      all = all.concat(res);
      if (!d.next) break;
      p += 1;
    }
    setArmDevices(all);
  };

  const COMPONENT_TYPES = ['MONITOR', 'RAM', 'SSD', 'OTHER'];
  const FREE_TYPES = ['RAM', 'SSD', 'OTHER'];

  const handleScanAdd = async () => {
    const serial = scanSerial.trim();
    if (!serial) return;
    setError(null);
    try {
      const d = await getDevices({ search: serial });
      const list = d.results || d;
      const exact = list.find((x) => x.serial_number.toLowerCase() === serial.toLowerCase());
      if (exact) {
        if (!COMPONENT_TYPES.includes(exact.device_type)) {
          setError('Это отдельное рабочее место — его нельзя сделать компонентом АРМ');
          return;
        }
        await setDeviceArm(exact.serial_number, armSelected);
        setScanSerial('');
        loadArm(armSelected);
      } else {
        setFormInitial({ serial_number: serial, arm: armSelected, device_type: 'OTHER' });
      }
    } catch (err) { setError(err.response?.data?.error || 'Ошибка привязки'); }
  };

  const handleDetach = async (d) => {
    setError(null);
    try {
      await setDeviceArm(d.serial_number, '');
      loadArm(armSelected);
    } catch (err) { setError(err.response?.data?.error || 'Ошибка отвязки'); }
  };

  const handleMove = async () => {
    if (!moveTarget || !moveArm.trim()) return;
    setError(null);
    try {
      await setDeviceArm(moveTarget.serial_number, moveArm.trim());
      setMoveTarget(null);
      setMoveArm('');
      loadArm(armSelected);
    } catch (err) { setError(err.response?.data?.error || 'Ошибка переноса'); }
  };

  const handlePvh = async (d) => {
    setError(null);
    try {
      await returnDeviceToPvh(d.serial_number);
      setNotice(`↩️ ${d.serial_number} возвращён на ПВХ`);
      loadArm(armSelected);
    } catch (err) { setError(err.response?.data?.error || 'Ошибка возврата на ПВХ'); }
  };

  const handleTransferArm = async () => {
    if (!system) return;
    setError(null);
    try {
      await createDocument({ device_serial: system.serial_number, doc_type: 'ACT_TRANSFER' });
      setNotice('📄 Акт передачи АРМ создан — подпишите его в разделе Документы, комплектующие перейдут следом');
    } catch (err) { setError(err.response?.data?.error || 'Ошибка создания акта'); }
  };

  const handleActArm = async () => {
    if (!actTarget) return;
    setError(null);
    try {
      await createDocument({ device_serial: actTarget.serial_number, doc_type: 'ACT_TRANSFER', target_arm: actArm.trim() });
      setNotice(`📄 Акт создан — после подписания ${actTarget.serial_number} перейдёт в АРМ «${actArm.trim() || '—'}»`);
      setActTarget(null);
      setActArm('');
    } catch (err) { setError(err.response?.data?.error || 'Ошибка создания акта'); }
  };

  const pages = Math.max(1, Math.ceil(count / 25));
  const system = armDevices.find((d) => d.device_type === 'SYSTEM');
  const components = armDevices.filter((d) => d.device_type !== 'SYSTEM');

  return (
    <div className="dashboard">
      <Header active="devices" />
      <main className="container devices-page">
        <div className="documents-header">
          <h1 className="page-title">🖥️ Устройства</h1>
          {canManage && tab === 'list' && (
            <div className="ledger-actions">
              <button className="btn btn-small btn-primary" onClick={() => setFormInitial({})}>➕ Добавить запись</button>
              <button className="btn btn-small btn-secondary" onClick={() => setShowImport(true)}>📥 Импорт Excel</button>
            </div>
          )}
        </div>

        <div className="inventory-tabs">
          <button className={`tab-btn ${tab === 'list' ? 'active' : ''}`} onClick={() => setTab('list')}>📋 Список</button>
          <button className={`tab-btn ${tab === 'arm' ? 'active' : ''}`} onClick={() => setTab('arm')}>🖥️ АРМ</button>
        </div>

        {notice && <div className="doc-notice">{notice}</div>}
        {error && <div className="alert alert-error">{error}</div>}

        {tab === 'list' && (
          <>
            <div className="verification-search">
              <input className="form-control" placeholder="Поиск: серийный, наименование, АРМ"
                value={search} onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { setQuery(search.trim()); setPage(1); } }} />
              <select className="form-control" style={{ width: 'auto' }} value={fStatus} onChange={(e) => { setFStatus(e.target.value); setPage(1); }}>
                <option value="">Все статусы</option>
                {STATUSES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
              <select className="form-control" style={{ width: 'auto' }} value={fType} onChange={(e) => { setFType(e.target.value); setPage(1); }}>
                <option value="">Все типы</option>
                {TYPES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
              <button className="btn btn-small btn-primary" onClick={() => { setQuery(search.trim()); setPage(1); }}>🔍</button>
            </div>

            <div className="devices-table-wrap">
              <table className="ledger-table devices-table">
                <thead>
                  <tr>
                    <th>Наименование</th><th>Серийный</th><th>Тип</th><th>Статус</th>
                    <th>АРМ</th><th>МОЛ</th><th>Закреплён</th><th>Локация</th><th>Примечания</th><th></th>
                  </tr>
                </thead>
                <tbody>
                  {devices.map((d) => (
                    <tr key={d.serial_number}>
                      <td>{d.name}</td>
                      <td className="mono">{d.serial_number}</td>
                      <td>{d.device_type_display}</td>
                      <td>{d.status_display}</td>
                      <td>{d.arm || '—'}</td>
                      <td>{d.mol_full_name || '—'}</td>
                      <td>{d.assigned_to_full_name || '—'}</td>
                      <td>{d.location_full_address || '—'}</td>
                      <td className="notes-cell" title={d.notes || ''}>{d.notes || '—'}</td>
                      <td className="row-actions">
                        {canManage && (
                          <>
                            <button className="btn btn-small btn-secondary" title="Редактировать"
                              onClick={() => setFormInitial({ ...d, _edit: true })}>✏️</button>
                            <button className="btn btn-small btn-secondary" title="Сменить статус"
                              onClick={() => setStatusDevice(d)}>🔄</button>
                          </>
                        )}
                        <button className="btn btn-small btn-secondary" title="История"
                          onClick={() => setHistoryDevice(d)}>📜</button>
                        <button className="btn btn-small btn-secondary" title="Документы устройства"
                          onClick={() => setDocsDevice(d)}>📄</button>
                      </td>
                    </tr>
                  ))}
                  {devices.length === 0 && <tr><td colSpan={10}>Ничего не найдено</td></tr>}
                </tbody>
              </table>
            </div>
            <div className="ledger-pagination">
              <button className="btn btn-small btn-secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>← Назад</button>
              <span className="form-text">стр. {page} из {pages} (всего {count})</span>
              <button className="btn btn-small btn-secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Вперёд →</button>
            </div>
          </>
        )}

        {tab === 'arm' && (
          <>
            <div className="verification-search">
              <input className="form-control" placeholder="Имя АРМ (частично): MSK, 115499..."
                value={armQuery} onChange={(e) => setArmQuery(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') searchArms(); }} />
              <button className="btn btn-small btn-primary" onClick={searchArms}>🔍 Найти АРМ</button>
            </div>
            {armNames.length > 0 && !armSelected && (
              <div className="arm-names">
                {armNames.map((n) => (
                  <button key={n} className="btn btn-small btn-secondary" onClick={() => loadArm(n)}>🖥️ {n}</button>
                ))}
              </div>
            )}
            {armSelected && (
              <div className="arm-card">
                <div className="documents-header">
                  <h2 className="arm-title">🖥️ {armSelected}</h2>
                  <div className="ledger-actions">
                    {canManage && system && (
                      <button className="btn btn-small btn-primary" onClick={handleTransferArm}>📄 Передать АРМ</button>
                    )}
                    <button className="btn btn-small btn-secondary" onClick={() => { setArmSelected(null); setArmDevices([]); }}>← К списку АРМ</button>
                  </div>
                </div>
                {system ? (
                  <div className="arm-system">
                    <strong>🖥️ {system.name}</strong>
                    <span className="mono"> {system.serial_number}</span>
                    <span> · {system.status_display}</span>
                    <span> · МОЛ: {system.mol_full_name || '—'}</span>
                    {system.assigned_to_full_name && <span> · 👤 {system.assigned_to_full_name}</span>}
                  </div>
                ) : <p className="form-text">Системный блок не найден в этом АРМ</p>}

                <h4>Комплектующие ({components.length}):</h4>
                <table className="ledger-table">
                  <thead><tr><th>Тип</th><th>Наименование</th><th>Серийный</th><th>Статус</th><th>МОЛ</th><th>Закреплён</th><th>Примечания</th><th></th></tr></thead>
                  <tbody>
                    {components.map((d) => (
                      <tr key={d.serial_number}>
                        <td>{d.device_type_display}</td>
                        <td>{d.name}</td>
                        <td className="mono">{d.serial_number}</td>
                        <td>{d.status_display}</td>
                        <td>{d.mol_full_name || '—'}</td>
                        <td>{d.assigned_to_full_name || '—'}</td>
                        <td className="notes-cell" title={d.notes || ''}>{d.notes || '—'}</td>
                        <td className="row-actions">
                          {canManage && FREE_TYPES.includes(d.device_type) && (
                            <>
                              <button className="btn btn-small btn-secondary" title="Перенести в другой АРМ" onClick={() => setMoveTarget(d)}>➡️</button>
                              <button className="btn btn-small btn-danger" title="Отвязать от АРМ" onClick={() => handleDetach(d)}>✖️</button>
                              {(d.device_type === 'RAM' || d.device_type === 'SSD') && (
                                <button className="btn btn-small btn-secondary" title="Вернуть на ПВХ" onClick={() => handlePvh(d)}>↩️</button>
                              )}
                            </>
                          )}
                          {canManage && d.device_type === 'MONITOR' && (
                            <button className="btn btn-small btn-primary" title="Перемещение/отвязка через акт ПП"
                              onClick={() => { setActTarget(d); setActArm(''); }}>📄 Акт</button>
                          )}
                          {canManage && (
                            <button className="btn btn-small btn-secondary" title="Сменить статус" onClick={() => setStatusDevice(d)}>🔄</button>
                          )}
                        </td>
                      </tr>
                    ))}
                    {components.length === 0 && <tr><td colSpan={8}>Комплектующих нет</td></tr>}
                  </tbody>
                </table>

                {canManage && (
                  <div className="verification-search" style={{ marginTop: '1rem' }}>
                    <input className="form-control" placeholder="Серийник компонента (сканер или вручную)"
                      value={scanSerial} onChange={(e) => setScanSerial(e.target.value)}
                      onKeyDown={(e) => { if (e.key === 'Enter') handleScanAdd(); }} />
                    <button className="btn btn-small btn-success" onClick={handleScanAdd}>➕ По серийнику</button>
                    <button className="btn btn-small btn-primary" onClick={() => setFormInitial({ arm: armSelected, device_type: 'MONITOR' })}>➕ Вручную</button>
                  </div>
                )}
              </div>
            )}
          </>
        )}

        {formInitial && (
          <DeviceFormModal initial={formInitial} onClose={() => setFormInitial(null)}
            onSaved={() => { setFormInitial(null); refresh(); }} />
        )}
        {statusDevice && (
          <StatusModal device={statusDevice} onClose={() => setStatusDevice(null)}
            onDone={() => { setStatusDevice(null); refresh(); }} />
        )}
        {showImport && <ImportModal onClose={() => setShowImport(false)} onDone={loadList} />}
        {historyDevice && <DeviceHistory device={historyDevice} onClose={() => setHistoryDevice(null)} />}
        {docsDevice && <DeviceDocumentsModal device={docsDevice} onClose={() => setDocsDevice(null)} />}
        {actTarget && (
          <div className="modal-overlay" onClick={() => setActTarget(null)}>
            <div className="modal-content" onClick={(e) => e.stopPropagation()}>
              <div className="modal-header">
                <h2>📄 Акт ПП: {actTarget.serial_number}</h2>
                <button className="btn-close" onClick={() => setActTarget(null)}>✕</button>
              </div>
              <div className="modal-body">
                <p className="form-text">
                  Монитор перемещается между АРМ только по акту приёма-передачи.
                  После подписания акта устройство перейдёт в указанный АРМ.
                </p>
                <div className="form-group">
                  <label>Новый АРМ (пусто — отвязать на ПВХ)</label>
                  <input className="form-control" value={actArm} onChange={(e) => setActArm(e.target.value)} autoFocus />
                </div>
              </div>
              <div className="modal-footer">
                <button className="btn btn-secondary" onClick={() => setActTarget(null)}>Отмена</button>
                <button className="btn btn-primary" onClick={handleActArm}>📄 Создать акт</button>
              </div>
            </div>
          </div>
        )}
        {moveTarget && (
          <div className="modal-overlay" onClick={() => setMoveTarget(null)}>
            <div className="modal-content" onClick={(e) => e.stopPropagation()}>
              <div className="modal-header">
                <h2>➡️ Перенести {moveTarget.serial_number}</h2>
                <button className="btn-close" onClick={() => setMoveTarget(null)}>✕</button>
              </div>
              <div className="modal-body">
                <div className="form-group">
                  <label>Новый АРМ</label>
                  <input className="form-control" value={moveArm} onChange={(e) => setMoveArm(e.target.value)} autoFocus />
                </div>
              </div>
              <div className="modal-footer">
                <button className="btn btn-secondary" onClick={() => setMoveTarget(null)}>Отмена</button>
                <button className="btn btn-primary" onClick={handleMove}>Перенести</button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export default DevicesPage;
