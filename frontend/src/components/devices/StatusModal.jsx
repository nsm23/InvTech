import React, { useState } from 'react';
import { changeDeviceStatus, lookupEmployee } from '../../services/devices';
import { TRANSITIONS, statusLabel } from '../../utils/devices';

const StatusModal = ({ device, onClose, onDone }) => {
  const allowed = TRANSITIONS[device.status] || [];
  const [target, setTarget] = useState(allowed[0] || '');
  const [empTab, setEmpTab] = useState('');
  const [emp, setEmp] = useState(null);
  const [reason, setReason] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const needsEmp = target === 'ASSIGNED';
  const needsReason = target === 'WRITE_OFF' || target === 'WRITTEN_OFF';
  const valid = target && (!needsEmp || emp) && (!needsReason || reason.trim());

  const lookup = async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    try {
      setEmp(await lookupEmployee(empTab.trim()));
      setEmpTab('');
      setError(null);
    } catch (err) {
      setError(err.response?.data?.error || 'Сотрудник не найден');
    }
  };

  const submit = async () => {
    setLoading(true);
    setError(null);
    try {
      await changeDeviceStatus(device.serial_number, {
        status: target,
        assigned_tab: emp?.tab_number || '',
        reason: reason.trim(),
      });
      onDone();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка смены статуса');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>🔄 Смена статуса: {device.name}</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          <p className="form-text">
            Текущий статус: <strong>{device.status_display}</strong> → серийный {device.serial_number}
          </p>
          {allowed.length === 0 ? (
            <div className="alert alert-error">Конечный статус — переходы недоступны</div>
          ) : (
            <>
              <div className="form-group">
                <label>Новый статус</label>
                <select className="form-control" value={target} onChange={(e) => { setTarget(e.target.value); setEmp(null); }}>
                  {allowed.map((s) => <option key={s} value={s}>{statusLabel(s)}</option>)}
                </select>
              </div>
              {needsEmp && (
                <div className="form-group">
                  <label>Закрепить за (табельный + Enter) *</label>
                  {emp ? (
                    <div className="picked-user">
                      <span>✅ <strong>{emp.full_name}</strong> ({emp.tab_number})</span>
                      <button type="button" className="remove-member" onClick={() => setEmp(null)}>✕</button>
                    </div>
                  ) : (
                    <input className="form-control" value={empTab} onChange={(e) => setEmpTab(e.target.value)} onKeyDown={lookup} />
                  )}
                </div>
              )}
              {needsReason && (
                <div className="form-group">
                  <label>Причина списания * (запишется в примечания)</label>
                  <textarea className="form-control" rows="2" value={reason} onChange={(e) => setReason(e.target.value)} />
                </div>
              )}
            </>
          )}
          {error && <div className="alert alert-error">{error}</div>}
        </div>
        <div className="modal-footer">
          <button className="btn btn-secondary" onClick={onClose}>Отмена</button>
          <button className="btn btn-primary" disabled={!valid || loading} onClick={submit}>
            {loading ? 'Применяю...' : '🔄 Подтвердить смену'}
          </button>
        </div>
      </div>
    </div>
  );
};

export default StatusModal;
