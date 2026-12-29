import React, { useState, useEffect } from 'react';
import Header from '../components/layout/Header';
import { useAuth } from '../hooks/useAuth';
import {
  getDocuments, getDocument, createDocument, sendToUser, signDocument, uploadScan, printDocument,
  cancelDocument,
} from '../services/documents';
import '../styles/inventory.css';
import '../styles/documents.css';

const STATUS_META = {
  DRAFT: ['📝', 'Черновик'],
  PENDING_USER: ['🕐', 'Ждёт пользователя'],
  PENDING_MOL: ['🕐', 'Ждёт МОЛ'],
  COMPLETED: ['✅', 'Подписан'],
  MANUAL_SIGNED: ['✅', 'Подписан вручную'],
  REJECTED: ['❌', 'Отменён'],
};
const TYPE_LABELS = { ACT_TRANSFER: '📄 Приём-передача', ACT_WRITEOFF: '🗑️ Списание' };

const CreateDocumentModal = ({ onClose, onCreated }) => {
  const [serial, setSerial] = useState('');
  const [docType, setDocType] = useState('ACT_TRANSFER');
  const [manual, setManual] = useState(false);
  const [targetArm, setTargetArm] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await createDocument({ device_serial: serial.trim(), doc_type: docType, manual, target_arm: targetArm.trim() || null });
      onCreated();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка создания документа');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>📄 Новый документ</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            <div className="form-group">
              <label>Серийный номер устройства *</label>
              <input type="text" className="form-control" value={serial}
                onChange={(e) => setSerial(e.target.value)} required autoFocus
                placeholder="Например: SN-12345" />
            </div>
            <div className="form-group">
              <label>Тип документа *</label>
              <select className="form-control" value={docType} onChange={(e) => setDocType(e.target.value)}>
                <option value="ACT_TRANSFER">Акт приёма-передачи</option>
                <option value="ACT_WRITEOFF">Акт списания</option>
              </select>
            </div>
            <div className="form-group">
              <label>Перевести в АРМ (для комплектующих, необязательно)</label>
              <input type="text" className="form-control" value={targetArm}
                onChange={(e) => setTargetArm(e.target.value)} placeholder="MSK-115499" />
            </div>
            <div className="form-group">
              <label className="doc-checkbox">
                <input type="checkbox" checked={manual} onChange={(e) => setManual(e.target.checked)} />
                Ручное подписание (распечатать, подписать, загрузить скан)
              </label>
            </div>
            {error && <div className="alert alert-error">{error}</div>}
          </div>
          <div className="modal-footer">
            <button type="button" className="btn btn-secondary" onClick={onClose}>Отмена</button>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Создание...' : '📄 Создать'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

const DocumentsPage = () => {
  const { user } = useAuth();
  const canManage = user?.roles?.includes('ADMIN') || user?.roles?.includes('MOL');
  const [docs, setDocs] = useState([]);
  const [status, setStatus] = useState('');
  const [query, setQuery] = useState('');
  const [search, setSearch] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [expanded, setExpanded] = useState(null);
  const [previewScan, setPreviewScan] = useState(null);
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelReason, setCancelReason] = useState('');
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => { load(); }, [status, query]);

  const load = async () => {
    try {
      const params = {};
      if (status) params.status = status;
      if (query) params.search = query;
      const d = await getDocuments(params);
      setDocs(d.results || d);
    } catch {
      setDocs([]);
    }
  };

  const act = async (fn, okMsg) => {
    setError(null);
    setNotice(null);
    try {
      await fn();
      setNotice(okMsg);
      load();
      if (expanded) {
        setExpanded({ id: expanded.id, detail: await getDocument(expanded.id) });
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка');
    }
  };

  const openDetail = async (id) => {
    if (expanded?.id === id) {
      setExpanded(null);
      return;
    }
    try {
      setExpanded({ id, detail: await getDocument(id) });
    } catch {
      setExpanded(null);
    }
  };

  const handleUpload = (id) => async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    await act(() => uploadScan(id, file), '✅ Скан загружен, документ подписан вручную');
  };

  return (
    <div className="dashboard">
      <Header active="documents" />
      <main className="container documents-page">
        <div className="documents-header">
          <h1 className="page-title">📄 Документы</h1>
          {canManage && (
            <button className="btn btn-small btn-primary" onClick={() => setShowCreate(true)}>
              ➕ Добавить запись
            </button>
          )}
        </div>

        <div className="verification-search">
          <input type="text" className="form-control"
            placeholder="Поиск: серийный номер или наименование"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') setQuery(search.trim()); }} />
          <button className="btn btn-small btn-primary" onClick={() => setQuery(search.trim())}>🔍</button>
        </div>

        <div className="filters" style={{ marginBottom: '1rem' }}>
          <button className={`filter-btn ${status === '' ? 'active' : ''}`} onClick={() => setStatus('')}>Все</button>
          {Object.entries(STATUS_META).map(([code, [, label]]) => (
            <button key={code} className={`filter-btn ${status === code ? 'active' : ''}`} onClick={() => setStatus(code)}>
              {label}
            </button>
          ))}
        </div>

        {notice && <div className="doc-notice">{notice}</div>}
        {error && <div className="alert alert-error">{error}</div>}

        {docs.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">📄</div>
            <h3>Документов нет</h3>
            <p>Создайте акт приёма-передачи или списания</p>
          </div>
        ) : (
          <div className="documents-list">
            {docs.map((d) => {
              const [icon, label] = STATUS_META[d.status] || ['📄', d.status];
              return (
                <div key={d.id} className="doc-card">
                  <div className="doc-main">
                    <div className="doc-info">
                      <h3>{TYPE_LABELS[d.doc_type] || d.doc_type} — {d.device_name}</h3>
                      <p className="doc-serial">SN: {d.serial_number}{d.inventory_number ? ` | INV: ${d.inventory_number}` : ''}</p>
                      <p className="doc-people">
                        👤 {d.assigned_to_name || '—'} · МОЛ: {d.mol_name || '—'}
                      </p>
                      <p className="doc-date">Создан: {new Date(d.created_at).toLocaleString('ru-RU')}</p>
                    </div>
                    <span className={`doc-status ${d.status === 'COMPLETED' || d.status === 'MANUAL_SIGNED' ? 'done' : d.status === 'REJECTED' ? 'bad' : 'wait'}`}>
                      {icon} {label}
                    </span>
                  </div>

                  <div className="doc-actions">
                    <button className="btn btn-small btn-secondary" onClick={() => openDetail(d.id)}>
                      {expanded?.id === d.id ? '🔼 Свернуть' : '🔽 Подробнее'}
                    </button>
                    {d.scan && (
                      <button className="btn btn-small btn-secondary" title="Предпросмотр скана"
                        onClick={() => setPreviewScan(d.scan)}>👁️</button>
                    )}
                    <button className="btn btn-small btn-secondary" onClick={() => printDocument(d.id)}>
                      🖨️ Печать
                    </button>
                    {canManage && d.status === 'DRAFT' && (
                      <label className="btn btn-small btn-success doc-upload-label">
                        📤 Загрузить скан
                        <input type="file" accept="image/*,.pdf" hidden onChange={handleUpload(d.id)} />
                      </label>
                    )}
                    {canManage && d.status === 'PENDING_USER' && (
                      <button className="btn btn-small btn-primary"
                        onClick={() => act(() => sendToUser(d.id), '📧 Ссылка на подписание отправлена пользователю')}>
                        📧 Отправить ссылку
                      </button>
                    )}
                    {canManage && d.status === 'PENDING_MOL' && (
                      <button className="btn btn-small btn-success"
                        onClick={() => act(() => signDocument(d.id), '✅ Документ подписан')}>
                        ✍️ Подписать
                      </button>
                    )}
                    {canManage && ['DRAFT', 'PENDING_USER', 'PENDING_MOL'].includes(d.status) && (
                      <button className="btn btn-small btn-danger" title="Отменить акт с причиной"
                        onClick={() => { setCancelTarget(d); setCancelReason(''); }}>🚫 Отменить</button>
                    )}
                  </div>

                  {expanded?.id === d.id && expanded.detail && (
                    <div className="doc-detail">
                      <h4>Подписанты:</h4>
                      <ul className="members-list">
                        {(expanded.detail.signers || []).map((s) => (
                          <li key={s.id}>
                            <span className="member-name">
                              {s.role === 'MOL' ? 'МОЛ' : 'Пользователь'}: {s.full_name || '—'}
                            </span>
                            <span className="member-tab">
                              {s.signed_at ? `✅ ${new Date(s.signed_at).toLocaleString('ru-RU')}` : '🕐 не подписано'}
                            </span>
                          </li>
                        ))}
                      </ul>
                      {expanded.detail.cancel_reason && (
                        <p className="rejection-reason">Причина отмены: {expanded.detail.cancel_reason}</p>
                      )}
                      <div className="ledger-actions" style={{ marginTop: '0.75rem' }}>
                        {expanded.detail.scan && (
                          <button className="btn btn-small btn-primary" onClick={() => setPreviewScan(expanded.detail.scan)}>
                            👁️ Предпросмотр скана
                          </button>
                        )}
                        <button className="btn btn-small btn-secondary" onClick={() => printDocument(expanded.detail.id)}>
                          🖨️ Печатная форма
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {showCreate && (
          <CreateDocumentModal
            onClose={() => setShowCreate(false)}
            onCreated={() => { setShowCreate(false); load(); }}
          />
        )}
        {cancelTarget && (
          <div className="modal-overlay" onClick={() => setCancelTarget(null)}>
            <div className="modal-content" onClick={(e) => e.stopPropagation()}>
              <div className="modal-header">
                <h2>🚫 Отмена акта №{cancelTarget.id}</h2>
                <button className="btn-close" onClick={() => setCancelTarget(null)}>✕</button>
              </div>
              <div className="modal-body">
                <div className="form-group">
                  <label>Причина отмены *</label>
                  <textarea className="form-control" rows="3" value={cancelReason}
                    onChange={(e) => setCancelReason(e.target.value)}
                    placeholder="Например: ошибка в данных, заявка отозвана..." />
                </div>
              </div>
              <div className="modal-footer">
                <button className="btn btn-secondary" onClick={() => setCancelTarget(null)}>Назад</button>
                <button className="btn btn-danger" disabled={!cancelReason.trim()}
                  onClick={() => act(async () => {
                    await cancelDocument(cancelTarget.id, cancelReason.trim());
                    setCancelTarget(null);
                  }, '🚫 Акт отменён')}>
                  🚫 Отменить акт
                </button>
              </div>
            </div>
          </div>
        )}
        {previewScan && (
          <div className="modal-overlay" onClick={() => setPreviewScan(null)}>
            <div className="modal-content modal-preview" onClick={(e) => e.stopPropagation()}>
              <div className="modal-header">
                <h2>👁️ Предпросмотр акта</h2>
                <button className="btn-close" onClick={() => setPreviewScan(null)}>✕</button>
              </div>
              <div className="modal-body">
                <iframe
                  src={previewScan.replace(/^https?:\/\/[^/]+/, '')}
                  title="Акт"
                  className="doc-preview-frame"
                />
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export default DocumentsPage;
