import React, { useState } from 'react';
import BulkUploadModal from './BulkUploadModal';
import { updateCommission } from '../../services/inventory';
import { lookupUser } from '../../services/users';

const CommissionCard = ({ commission, onEdit, canEdit = false }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showBulkModal, setShowBulkModal] = useState(false);

  return (
    <>
      <div className="commission-card">
        <div className="commission-header">
          <div className="commission-info">
            <h3>{commission.name}</h3>
            <p>👤 Председатель: {commission.chairman_name || '—'}</p>
            <p>👥 Участников: {commission.members_count || 0}</p>
          </div>
          <div className="commission-actions">
            <span className={`status-badge ${commission.is_active ? 'active' : 'inactive'}`}>
              {commission.is_active ? '✅ Активна' : '❌ Завершена'}
            </span>
            <button
              className="btn btn-small btn-secondary"
              onClick={() => setIsExpanded(!isExpanded)}
            >
              {isExpanded ? '🔼 Свернуть' : '🔽 Состав'}
            </button>
            {canEdit && (
              <>
                <button
                  className="btn btn-small btn-success"
                  onClick={() => setShowBulkModal(true)}
                  title="Массовая загрузка серийников списком или Excel"
                >
                  📤 Массовая загрузка
                </button>
                <button
                  className="btn btn-small btn-primary"
                  onClick={() => setShowEditModal(true)}
                >
                  ✏️ Редактировать
                </button>
              </>
            )}
          </div>
        </div>

        {isExpanded && (
          <div className="commission-members">
            <h4>Состав комиссии:</h4>
            {commission.members_detail && commission.members_detail.length > 0 ? (
              <ul className="members-list">
                {commission.members_detail.map((member) => (
                  <li key={member.id}>
                    <span className="member-name">{member.full_name}</span>
                    <span className="member-tab">({member.tab_number})</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="no-members">Участники не добавлены</p>
            )}
          </div>
        )}
      </div>

      {showBulkModal && (
        <BulkUploadModal
          commission={commission}
          onClose={() => setShowBulkModal(false)}
          onDone={onEdit}
        />
      )}

      {showEditModal && (
        <EditCommissionModal
          commission={commission}
          onClose={() => setShowEditModal(false)}
          onSave={() => {
            setShowEditModal(false);
            onEdit();
          }}
        />
      )}
    </>
  );
};

const EditCommissionModal = ({ commission, onClose, onSave }) => {
  const [name, setName] = useState(commission.name);
  const [chairman, setChairman] = useState(
    commission.chairman ? { id: commission.chairman, full_name: commission.chairman_name, tab_number: '' } : null
  );
  const [chairmanTab, setChairmanTab] = useState('');
  const [members, setMembers] = useState(commission.members_detail || []);
  const [memberTab, setMemberTab] = useState('');
  const [reason, setReason] = useState('');
  const [lookupError, setLookupError] = useState(null);
  const [loading, setLoading] = useState(false);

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
      setLookupError(err.response?.data?.error || 'Не найден');
    }
  };

  const handleMemberAdd = async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    setLookupError(null);
    const tab = memberTab.trim();
    if (!tab) return;
    if (members.some(m => m.tab_number === tab)) {
      setLookupError('Уже добавлен');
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

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!reason.trim()) { alert('Укажите причину изменений!'); return; }
    if (!chairman) { alert('Выберите председателя'); return; }
    setLoading(true);
    try {
      await updateCommission(commission.id, {
        name: name.trim(),
        chairman: chairman.id,
        members: members.map(m => m.id),
        change_reason: reason.trim(),
      });
      onSave();
    } catch (err) {
      alert(err.response?.data?.detail || 'Ошибка при обновлении');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>✏️ Редактировать комиссию</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            <div className="form-group">
              <label>Название комиссии *</label>
              <input type="text" className="form-control" value={name}
                onChange={(e) => setName(e.target.value)} required />
            </div>

            <div className="form-group">
              <label>Председатель *</label>
              {chairman ? (
                <div className="picked-user">
                  <span>✅ <strong>{chairman.full_name}</strong>{chairman.tab_number ? ` (${chairman.tab_number})` : ''}</span>
                  <button type="button" className="remove-member" onClick={() => setChairman(null)}>✕</button>
                </div>
              ) : (
                <input type="text" className="form-control" value={chairmanTab}
                  onChange={(e) => setChairmanTab(e.target.value)}
                  onKeyDown={handleChairmanLookup}
                  placeholder="Табельный номер + Enter" />
              )}
            </div>

            <div className="form-group">
              <label>Участники ({members.length})</label>
              <input type="text" className="form-control" value={memberTab}
                onChange={(e) => setMemberTab(e.target.value)}
                onKeyDown={handleMemberAdd}
                placeholder="Табельный номер + Enter (можно несколько)" />
              {members.length > 0 && (
                <div className="selected-members">
                  {members.map(m => (
                    <span key={m.id} className="member-tag">
                      {m.full_name} ({m.tab_number})
                      <button type="button" className="remove-member"
                        onClick={() => setMembers(members.filter(x => x.id !== m.id))}>✕</button>
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div className="form-group">
              <label>Причина изменений * <span className="required">(обязательно)</span></label>
              <textarea className="form-control" value={reason}
                onChange={(e) => setReason(e.target.value)} required rows="3"
                placeholder="Например: Добавлен новый участник, изменён председатель..." />
            </div>

            {lookupError && <div className="alert alert-error">{lookupError}</div>}
          </div>

          <div className="modal-footer">
            <button type="button" className="btn btn-secondary" onClick={onClose}>Отмена</button>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Сохранение...' : 'Сохранить'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default CommissionCard;
