import React, { useState } from 'react';
import { lookupUser } from '../../services/users';

const CreateCommissionModal = ({ onClose, onCreate }) => {
  const [name, setName] = useState('');
  const [chairman, setChairman] = useState(null); // объект пользователя
  const [chairmanTab, setChairmanTab] = useState('');
  const [members, setMembers] = useState([]); // массив объектов
  const [memberTab, setMemberTab] = useState('');
  const [lookupError, setLookupError] = useState(null);
  const [loading, setLoading] = useState(false);

  // Поиск председателя по табельному (Enter)
  const handleChairmanLookup = async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    setLookupError(null);
    const tab = chairmanTab.trim();
    if (!tab) return;
    try {
      const user = await lookupUser(tab);
      setChairman(user);
      setChairmanTab('');
    } catch (err) {
      setChairman(null);
      setLookupError(err.response?.data?.error || 'Не найден');
    }
  };

  // Добавление участника по табельному (Enter) — можно много
  const handleMemberAdd = async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    setLookupError(null);
    const tab = memberTab.trim();
    if (!tab) return;
    if (members.some(m => m.tab_number === tab)) {
      setLookupError('Этот сотрудник уже добавлен');
      return;
    }
    try {
      const user = await lookupUser(tab);
      setMembers([...members, user]);
      setMemberTab('');
    } catch (err) {
      setLookupError(err.response?.data?.error || 'Не найден');
    }
  };

  const removeMember = (id) => setMembers(members.filter(m => m.id !== id));

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) { alert('Введите название комиссии'); return; }
    if (!chairman) { alert('Выберите председателя (введите табельный + Enter)'); return; }
    setLoading(true);
    try {
      await onCreate({
        name: name.trim(),
        chairman: chairman.id,
        members: members.map(m => m.id),
      });
      onClose();
    } catch (err) {
      console.error('Ошибка создания комиссии:', err);
      alert('Ошибка при создании комиссии');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>➕ Создать комиссию</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            <div className="form-group">
              <label>Название комиссии *</label>
              <input
                type="text"
                className="form-control"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                placeholder="Например: Инвентаризация Q1 2026"
                autoFocus
              />
            </div>

            {/* Председатель */}
            <div className="form-group">
              <label>Председатель *</label>
              {chairman ? (
                <div className="picked-user">
                  <span>✅ <strong>{chairman.full_name}</strong> ({chairman.tab_number}){chairman.position ? ` — ${chairman.position}` : ''}</span>
                  <button type="button" className="remove-member" onClick={() => setChairman(null)}>✕</button>
                </div>
              ) : (
                <input
                  type="text"
                  className="form-control"
                  value={chairmanTab}
                  onChange={(e) => setChairmanTab(e.target.value)}
                  onKeyDown={handleChairmanLookup}
                  placeholder="Табельный номер + Enter"
                />
              )}
            </div>

            {/* Участники — множественный выбор */}
            <div className="form-group">
              <label>Участники ({members.length})</label>
              <input
                type="text"
                className="form-control"
                value={memberTab}
                onChange={(e) => setMemberTab(e.target.value)}
                onKeyDown={handleMemberAdd}
                placeholder="Табельный номер + Enter (можно добавить несколько)"
              />
              {members.length > 0 && (
                <div className="selected-members">
                  {members.map(m => (
                    <span key={m.id} className="member-tag" title={m.position || ''}>
                      {m.full_name} ({m.tab_number})
                      <button type="button" className="remove-member" onClick={() => removeMember(m.id)}>✕</button>
                    </span>
                  ))}
                </div>
              )}
            </div>

            {lookupError && <div className="alert alert-error">{lookupError}</div>}
          </div>

          <div className="modal-footer">
            <button type="button" className="btn btn-secondary" onClick={onClose}>Отмена</button>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Создание...' : 'Создать'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default CreateCommissionModal;
