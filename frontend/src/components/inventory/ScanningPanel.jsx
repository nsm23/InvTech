import React, { useState, useEffect, useRef } from 'react';
import { useAuth } from '../../hooks/useAuth';
import {
  getInspectors,
  getShifts,
  openShiftFor,
  closeShift,
  pauseShift,
  resumeShift,
  scanInShift,
  getAuditResults,
  softDeleteResult,
  exportShift,
  getLocations,
  setShiftLocation,
} from '../../services/inventory';
import { formatDateTime } from '../../utils/format';

// Карта русской раскладки ЙЦУКЕН → английской QWERTY
// Сканер ШК работает как клавиатура — при русской раскладке SN-123 превращается в ЫТ-123
const RU_TO_EN = {
  'й':'q','ц':'w','у':'e','к':'r','е':'t','н':'y','г':'u','ш':'i','щ':'o','з':'p','х':'[','ъ':']',
  'ф':'a','ы':'s','в':'d','а':'f','п':'g','р':'h','о':'j','л':'k','д':'l','ж':';','э':"'",
  'я':'z','ч':'x','с':'c','м':'v','и':'b','т':'n','ь':'m','б':',','ю':'.',
};

const hasCyrillic = (text) => /[а-яёА-ЯЁ]/.test(text);

const convertLayout = (text) => {
  return text.split('').map(ch => {
    const lower = ch.toLowerCase();
    if (RU_TO_EN[lower]) {
      const converted = RU_TO_EN[lower];
      return ch === lower ? converted : converted.toUpperCase();
    }
    return ch;
  }).join('');
};

const ScanningPanel = () => {
  const { user } = useAuth();
  const [inspectors, setInspectors] = useState([]);
  const [selectedInspector, setSelectedInspector] = useState('');
  const [activeShift, setActiveShift] = useState(null);
  const [serial, setSerial] = useState('');
  const [results, setResults] = useState([]);
  const [lastScan, setLastScan] = useState(null);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReason, setDeleteReason] = useState('');
  const [shiftsHistory, setShiftsHistory] = useState([]);
  const [viewingShift, setViewingShift] = useState(null);
  const [locations, setLocations] = useState([]);
  const serialInputRef = useRef(null);

  useEffect(() => {
    loadInspectors();
    loadActiveShift();
    loadShiftsHistory();
    loadLocations();
  }, []);

  const loadLocations = async () => {
    try {
      const data = await getLocations();
      setLocations(data.results || data);
    } catch (err) {
      console.error('Ошибка загрузки локаций:', err);
    }
  };

  const handleLocationChange = async (locationId) => {
    try {
      const data = await setShiftLocation(activeShift.id, locationId || null);
      setActiveShift({ ...activeShift, location: data.location_id, location_address: data.location });
      serialInputRef.current?.focus();
    } catch (err) {
      setError('Ошибка установки локации');
    }
  };

  useEffect(() => {
    if (activeShift) {
      loadResults();
      // Фокус на поле ввода — сканер работает как клавиатура
      serialInputRef.current?.focus();
    }
  }, [activeShift]);

  const loadInspectors = async () => {
    try {
      const data = await getInspectors();
      setInspectors(data);
    } catch (err) {
      console.error('Ошибка загрузки проверяющих:', err);
    }
  };

  const loadActiveShift = async () => {
    try {
      const data = await getShifts();
      const shifts = data.results || data;
      // Ищем активную или на паузе смену
      const active = shifts.find(s =>
        (s.status === 'ACTIVE' || s.status === 'PAUSED') && s.opened_by === user?.id
      );
      if (active) setActiveShift(active);
    } catch (err) {
      console.error('Ошибка загрузки смен:', err);
    }
  };

  const loadShiftsHistory = async () => {
    try {
      const data = await getShifts();
      setShiftsHistory(data.results || data);
    } catch (err) {
      console.error('Ошибка загрузки истории смен:', err);
    }
  };

  const handleViewShift = async (shift) => {
    setViewingShift(shift);
    try {
      const data = await getAuditResults({ shift: shift.id });
      setResults(data.results || data);
    } catch (err) {
      console.error('Ошибка загрузки результатов:', err);
    }
  };

  const handleBackFromView = () => {
    setViewingShift(null);
    setResults([]);
    loadShiftsHistory();
  };

  const handleExport = async (shiftId) => {
    try {
      await exportShift(shiftId);
    } catch (err) {
      alert('Ошибка выгрузки Excel');
    }
  };

  const loadResults = async () => {
    if (!activeShift) return;
    try {
      const data = await getAuditResults({ shift: activeShift.id });
      setResults(data.results || data);
    } catch (err) {
      console.error('Ошибка загрузки результатов:', err);
    }
  };

  const handleOpenShift = async () => {
    if (!selectedInspector) {
      setError('Выберите проверяющего');
      return;
    }
    setError(null);
    try {
      const shift = await openShiftFor(selectedInspector);
      setActiveShift(shift);
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка открытия смены');
    }
  };

  const handleScan = async (e) => {
    e.preventDefault();
    if (!serial.trim() || scanning) return;
    if (hasCyrillic(serial)) {
      setError('Русская раскладка! Исправьте серийный номер перед сканированием.');
      return;
    }

    setScanning(true);
    setError(null);
    try {
      const data = await scanInShift(activeShift.id, serial.trim());
      setLastScan(data);
      setSerial('');
      loadResults();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка сканирования');
    } finally {
      setScanning(false);
      serialInputRef.current?.focus();
    }
  };

  const handlePause = async () => {
    try {
      await pauseShift(activeShift.id);
      setActiveShift({ ...activeShift, status: 'PAUSED' });
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка паузы');
    }
  };

  const handleResume = async () => {
    try {
      await resumeShift(activeShift.id);
      setActiveShift({ ...activeShift, status: 'ACTIVE' });
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка возобновления');
    }
  };

  const handleClose = async () => {
    if (!window.confirm('Закрыть смену? Результаты сохранятся в истории — их можно посмотреть и выгрузить в Excel.')) return;
    try {
      await closeShift(activeShift.id);
      setActiveShift(null);
      setResults([]);
      setLastScan(null);
      loadShiftsHistory();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка закрытия смены');
    }
  };

  const handleDelete = async () => {
    if (!deleteReason.trim()) {
      alert('Укажите причину удаления!');
      return;
    }
    try {
      await softDeleteResult(deleteTarget.id, deleteReason);
      setDeleteTarget(null);
      setDeleteReason('');
      loadResults();
    } catch (err) {
      alert(err.response?.data?.error || 'Ошибка удаления');
    }
  };

  const statusLabel = (status) => {
    const labels = {
      VERIFIED: '✅ Определено',
      UNVERIFIED: '⚠️ Неопределено',
      DELETED: '🗑️ Удалено',
    };
    return labels[status] || status;
  };

  return (
    <div className="scanning-panel">
      {/* Режим просмотра закрытой смены */}
      {viewingShift && (
        <>
          <div className="shift-header">
            <div className="shift-info">
              <h3>📖 Просмотр смены — {viewingShift.commission_name}</h3>
              <p>
                👤 Проверяющий: <strong>{viewingShift.opened_by_name || '—'}</strong>
                {' | '}Статус: <strong>{viewingShift.status === 'CLOSED' ? '⏹️ Закрыта' : viewingShift.status}</strong>
                {' | '}Сканов: <strong>{results.filter(r => r.status !== 'DELETED').length}</strong>
              </p>
            </div>
            <div className="shift-actions">
              <button className="btn btn-small btn-primary" onClick={() => handleExport(viewingShift.id)}>
                📥 Выгрузить Excel
              </button>
              <button className="btn btn-small btn-secondary" onClick={handleBackFromView}>
                ← Назад к сменам
              </button>
            </div>
          </div>

          <div className="scan-results-wrapper">
            <table className="scan-results-table">
              <thead>
                <tr>
                  <th>Время</th>
                  <th>Серийный</th>
                  <th>Инвентарный</th>
                  <th>Наименование</th>
                  <th>Статус</th>
                  <th>Кто сканировал</th>
                </tr>
              </thead>
              <tbody>
                {results.map(r => (
                  <tr key={r.id} className={r.status === 'DELETED' ? 'row-deleted' : ''}>
                    <td>{formatDateTime(r.scanned_at)}</td>
                    <td className="code-cell">{r.serial_number}</td>
                    <td className="code-cell">{r.inventory_number || '—'}</td>
                    <td>{r.device_name || '—'}</td>
                    <td>
                      {statusLabel(r.status)}
                      {r.is_duplicate && <span className="dup-badge">🔁</span>}
                      {r.status === 'DELETED' && r.deletion_reason && (
                        <div className="deletion-reason">Причина: {r.deletion_reason}</div>
                      )}
                    </td>
                    <td>{r.scanned_by_name || '—'}</td>
                  </tr>
                ))}
                {results.length === 0 && (
                  <tr><td colSpan="6" className="empty-row">В этой смене нет сканирований</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* Нет активной смены — открываем + история */}
      {!activeShift && !viewingShift && (
        <>
        <div className="shift-open-form">
          <h3>📋 Открыть смену сканирования</h3>
          <div className="shift-open-row">
            <select
              className="form-control"
              value={selectedInspector}
              onChange={(e) => setSelectedInspector(e.target.value)}
            >
              <option value="">— Выберите проверяющего —</option>
              {inspectors.map(i => (
                <option key={`${i.commission_id}-${i.user_id}`} value={i.user_id}>
                  {i.full_name} ({i.tab_number}) — {i.commission_name}
                </option>
              ))}
            </select>
            <button className="btn btn-primary" onClick={handleOpenShift}>
              ▶️ Открыть смену
            </button>
          </div>
          {inspectors.length === 0 && (
            <p className="form-text">Нет проверяющих в активных комиссиях — сначала создайте комиссию и добавьте участников</p>
          )}
          {error && <div className="alert alert-error">{error}</div>}
        </div>

        {/* История смен */}
        <div className="shifts-history">
          <h3>📜 История смен</h3>
          {shiftsHistory.length === 0 ? (
            <p className="form-text">Смен пока не было</p>
          ) : (
            <div className="scan-results-wrapper">
              <table className="scan-results-table">
                <thead>
                  <tr>
                    <th>Открыта</th>
                    <th>Комиссия</th>
                    <th>Проверяющий</th>
                    <th>Статус</th>
                    <th>Сканов</th>
                    <th>Действия</th>
                  </tr>
                </thead>
                <tbody>
                  {shiftsHistory.map(s => (
                    <tr key={s.id}>
                      <td>{formatDateTime(s.opened_at)}</td>
                      <td>{s.commission_name}</td>
                      <td>{s.opened_by_name || '—'}</td>
                      <td>
                        {s.status === 'ACTIVE' && '🟢 Активна'}
                        {s.status === 'PAUSED' && '⏸️ Пауза'}
                        {s.status === 'CLOSED' && '⏹️ Закрыта'}
                      </td>
                      <td>{s.scan_count}</td>
                      <td className="history-actions">
                        <button className="btn btn-small btn-secondary" onClick={() => handleViewShift(s)}>
                          👁️ Просмотр
                        </button>
                        <button className="btn btn-small btn-primary" onClick={() => handleExport(s.id)}>
                          📥 Excel
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
        </>
      )}

      {/* Активная смена */}
      {activeShift && (
        <>
          <div className="shift-header">
            <div className="shift-info">
              <h3>
                {activeShift.status === 'PAUSED' ? '⏸️ Смена на паузе' : '🟢 Смена активна'}
                {' — '}{activeShift.commission_name}
              </h3>
              <p>
                👤 Проверяющий: <strong>{activeShift.opened_by_name || '—'}</strong>
                {' | '}Отсканировано: <strong>{results.filter(r => r.status !== 'DELETED').length}</strong>
              </p>
            </div>
            <div className="shift-actions">
              {activeShift.status === 'ACTIVE' ? (
                <button className="btn btn-small btn-secondary" onClick={handlePause}>
                  ⏸️ Пауза
                </button>
              ) : (
                <button className="btn btn-small btn-primary" onClick={handleResume}>
                  ▶️ Возобновить
                </button>
              )}
              <button className="btn btn-small btn-danger" onClick={handleClose}>
                ⏹️ Закрыть смену
              </button>
            </div>
          </div>

          {/* Локация сканирования — этаж, кабинет */}
          <div className="scan-location-row">
            <label>📍 Локация сканирования:</label>
            <select
              className="form-control"
              value={activeShift.location || ''}
              onChange={(e) => handleLocationChange(e.target.value)}
            >
              <option value="">— Не указана —</option>
              {locations.map(loc => (
                <option key={loc.id} value={loc.id}>
                  {loc.full_address}
                </option>
              ))}
            </select>
            {activeShift.location_address && (
              <span className="location-current">✅ {activeShift.location_address}</span>
            )}
          </div>

          {/* Поле сканирования */}
          <form onSubmit={handleScan} className="scan-form">
            <input
              ref={serialInputRef}
              type="text"
              className={`scan-input ${hasCyrillic(serial) ? 'scan-input-warning' : ''}`}
              placeholder="Наведите сканер или введите серийный номер + Enter"
              value={serial}
              onChange={(e) => setSerial(e.target.value)}
              disabled={activeShift.status !== 'ACTIVE' || scanning}
              autoFocus
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={activeShift.status !== 'ACTIVE' || scanning || !serial.trim() || hasCyrillic(serial)}
            >
              {scanning ? '⏳' : '📋 Сканировать'}
            </button>
          </form>

          {/* Предупреждение о русской раскладке */}
          {hasCyrillic(serial) && (
            <div className="layout-warning">
              <span>⚠️ <strong>Русская раскладка!</strong> Сканер ввёл русские буквы. Переключите раскладку (Alt+Shift / Win+Space) и сканируйте заново.</span>
              <button
                type="button"
                className="btn btn-small btn-warning"
                onClick={() => {
                  setSerial(convertLayout(serial));
                  serialInputRef.current?.focus();
                }}
              >
                🔄 Исправить автоматически
              </button>
            </div>
          )}

          {error && <div className="alert alert-error">{error}</div>}

          {/* Последний скан */}
          {lastScan && (
            <div className={`last-scan ${lastScan.found_in_db ? 'found' : 'not-found'}`}>
              {lastScan.found_in_db ? (
                <>
                  <strong>✅ {lastScan.device_info?.name}</strong>
                  <span>МОЛ: {lastScan.device_info?.mol || '—'} | Закреплён: {lastScan.device_info?.assigned_to || '—'}</span>
                </>
              ) : (
                <strong>⚠️ Не найдено в базе: {lastScan.result?.serial_number}</strong>
              )}
              {lastScan.duplicate_info && (
                <div className="duplicate-warning">
                  🔁 Уже сканировал: {lastScan.duplicate_info.scanned_by} ({formatDateTime(lastScan.duplicate_info.scanned_at)})
                </div>
              )}
            </div>
          )}

          {/* Таблица результатов */}
          <div className="scan-results-wrapper">
            <table className="scan-results-table">
              <thead>
                <tr>
                  <th>Время</th>
                  <th>Серийный</th>
                  <th>Инвентарный</th>
                  <th>Наименование</th>
                  <th>Статус</th>
                  <th>Кто сканировал</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {results.map(r => (
                  <tr key={r.id} className={r.status === 'DELETED' ? 'row-deleted' : ''}>
                    <td>{formatDateTime(r.scanned_at)}</td>
                    <td className="code-cell">{r.serial_number}</td>
                    <td className="code-cell">{r.inventory_number || '—'}</td>
                    <td>{r.device_name || '—'}</td>
                    <td>
                      {statusLabel(r.status)}
                      {r.is_duplicate && <span className="dup-badge" title="Повторное сканирование">🔁</span>}
                      {r.status === 'DELETED' && r.deletion_reason && (
                        <div className="deletion-reason">Причина: {r.deletion_reason}</div>
                      )}
                    </td>
                    <td>{r.scanned_by_name || '—'}</td>
                    <td>
                      {r.status !== 'DELETED' && r.scanned_by === user?.id && (
                        <button
                          className="btn btn-small btn-danger"
                          title="Удалить (только свои сканы)"
                          onClick={() => setDeleteTarget(r)}
                        >
                          🗑️
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {results.length === 0 && (
                  <tr>
                    <td colSpan="7" className="empty-row">Пока нет сканирований — наведите сканер!</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* Модалка удаления с причиной */}
      {deleteTarget && (
        <div className="modal-overlay" onClick={() => setDeleteTarget(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>🗑️ Удалить скан</h2>
              <button className="btn-close" onClick={() => setDeleteTarget(null)}>✕</button>
            </div>
            <div className="modal-body">
              <p>Серийный номер: <strong>{deleteTarget.serial_number}</strong></p>
              <div className="form-group">
                <label>Причина удаления * <span className="required">(обязательно)</span></label>
                <textarea
                  className="form-control"
                  rows="3"
                  value={deleteReason}
                  onChange={(e) => setDeleteReason(e.target.value)}
                  placeholder="Например: неправильно отсканировал, не то устройство..."
                  autoFocus
                />
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={() => setDeleteTarget(null)}>Отмена</button>
              <button className="btn btn-danger" onClick={handleDelete}>Удалить</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ScanningPanel;
