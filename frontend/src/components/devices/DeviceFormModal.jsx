import React, { useState, useEffect } from 'react';
import { createDevice, updateDevice } from '../../services/devices';
import { lookupUser } from '../../services/users';
import { lookupEmployee } from '../../services/devices';
import { getLocations } from '../../services/inventory';
import { TYPES } from '../../utils/devices';

const DeviceFormModal = ({ initial, onClose, onSaved }) => {
  const editing = Boolean(initial?._edit);
  const [form, setForm] = useState({
    serial_number: initial?.serial_number || '',
    name: initial?.name || '',
    device_type: initial?.device_type || 'OTHER',
    inventory_number: initial?.inventory_number || '',
    arm: initial?.arm || '',
    notes: initial?.notes || '',
    purchase_date: initial?.purchase_date || '',
    useful_life_years: initial?.useful_life_years || '',
    location: initial?.location || '',
  });
  const [mol, setMol] = useState(initial?.mol ? { id: initial.mol, full_name: initial.mol_full_name, tab_number: initial.mol_tab_number } : null);
  const [molTab, setMolTab] = useState('');
  const [emp, setEmp] = useState(initial?.assigned_to ? { id: initial.assigned_to, full_name: initial.assigned_to_full_name, tab_number: initial.assigned_to_tab_number } : null);
  const [empTab, setEmpTab] = useState('');
  const [locations, setLocations] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => { getLocations().then((d) => setLocations(d.results || d)).catch(() => {}); }, []);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const lookupMol = async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    try {
      setMol(await lookupUser(molTab.trim()));
      setMolTab('');
      setError(null);
    } catch (err) { setError(err.response?.data?.error || 'МОЛ не найден'); }
  };
  const lookupEmp = async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    try {
      setEmp(await lookupEmployee(empTab.trim()));
      setEmpTab('');
      setError(null);
    } catch (err) { setError(err.response?.data?.error || 'Сотрудник не найден'); }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    const payload = {
      ...form,
      useful_life_years: form.useful_life_years ? Number(form.useful_life_years) : null,
      purchase_date: form.purchase_date || null,
      location: form.location || null,
      mol: mol?.id || null,
      assigned_to: emp?.id || null,
    };
    try {
      if (editing) await updateDevice(initial.serial_number, payload);
      else await createDevice({ ...payload, serial_number: form.serial_number.trim() });
      onSaved();
    } catch (err) {
      const d = err.response?.data;
      setError(typeof d === 'object' ? Object.values(d).flat().join(' ') : 'Ошибка сохранения');
    } finally { setLoading(false); }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>{editing ? '✏️ Редактировать устройство' : '➕ Новое устройство'}</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            <div className="form-group">
              <label>Серийный номер *</label>
              <input className="form-control" value={form.serial_number} onChange={set('serial_number')}
                required disabled={editing} />
            </div>
            <div className="form-group">
              <label>Наименование *</label>
              <input className="form-control" value={form.name} onChange={set('name')} required />
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Тип</label>
                <select className="form-control" value={form.device_type} onChange={set('device_type')}>
                  {TYPES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Инвентарный номер</label>
                <input className="form-control" value={form.inventory_number} onChange={set('inventory_number')} />
              </div>
            </div>
            <div className="form-group">
              <label>АРМ (для комплектующих — имя АРМ системника)</label>
              <input className="form-control" value={form.arm} onChange={set('arm')} placeholder="MSK-115499" />
            </div>
            <div className="form-group">
              <label>МОЛ (табельный + Enter)</label>
              {mol ? (
                <div className="picked-user">
                  <span>✅ <strong>{mol.full_name}</strong> ({mol.tab_number})</span>
                  <button type="button" className="remove-member" onClick={() => setMol(null)}>✕</button>
                </div>
              ) : (
                <input className="form-control" value={molTab} onChange={(e) => setMolTab(e.target.value)} onKeyDown={lookupMol} />
              )}
            </div>
            <div className="form-group">
              <label>Закреплён за (табельный + Enter)</label>
              {emp ? (
                <div className="picked-user">
                  <span>✅ <strong>{emp.full_name}</strong> ({emp.tab_number})</span>
                  <button type="button" className="remove-member" onClick={() => setEmp(null)}>✕</button>
                </div>
              ) : (
                <input className="form-control" value={empTab} onChange={(e) => setEmpTab(e.target.value)} onKeyDown={lookupEmp} />
              )}
            </div>
            <div className="form-group">
              <label>Локация</label>
              <select className="form-control" value={form.location} onChange={set('location')}>
                <option value="">— не указана —</option>
                {locations.map((l) => <option key={l.id} value={l.id}>{l.full_address}</option>)}
              </select>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label>Дата покупки</label>
                <input type="date" className="form-control" value={form.purchase_date} onChange={set('purchase_date')} />
              </div>
              <div className="form-group">
                <label>Срок службы (лет)</label>
                <input type="number" min="1" className="form-control" value={form.useful_life_years} onChange={set('useful_life_years')} />
              </div>
            </div>
            <div className="form-group">
              <label>Примечания (номера заявок)</label>
              <input className="form-control" value={form.notes} onChange={set('notes')} />
            </div>
            {error && <div className="alert alert-error">{error}</div>}
          </div>
          <div className="modal-footer">
            <button type="button" className="btn btn-secondary" onClick={onClose}>Отмена</button>
            <button type="submit" className="btn btn-primary" disabled={loading}>{loading ? 'Сохранение...' : 'Сохранить'}</button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default DeviceFormModal;
