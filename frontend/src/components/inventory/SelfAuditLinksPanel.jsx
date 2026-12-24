import React, { useState, useEffect } from 'react';
import { startSelfAudit } from '../../services/selfAudit';
import client from '../../api/client';
import { formatDateTime } from '../../utils/format';

const SelfAuditLinksPanel = () => {
  const [tabNumber, setTabNumber] = useState('');
  const [generated, setGenerated] = useState(null);
  const [links, setLinks] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => { loadLinks(); }, []);

  const loadLinks = async () => {
    try {
      const { data } = await client.get('/inventory/self-audit-links/');
      setLinks(data.results || data);
    } catch (err) {
      console.error('Ошибка загрузки ссылок:', err);
    }
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const data = await startSelfAudit(tabNumber.trim());
      setGenerated(data);
      setTabNumber('');
      loadLinks();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка генерации');
    } finally {
      setLoading(false);
    }
  };

  const fullUrl = (token) => `${window.location.origin}/self-audit/${token}`;

  const copyLink = (token) => {
    navigator.clipboard.writeText(fullUrl(token));
    alert('Ссылка скопирована!');
  };

  return (
    <div className="selfaudit-links-panel">
      {/* Генерация */}
      <div className="selfaudit-generate">
        <h3>🔗 Сформировать ссылку для сотрудника</h3>
        <form onSubmit={handleGenerate} className="selfaudit-generate-form">
          <input
            type="text" className="form-control" required
            value={tabNumber}
            onChange={(e) => setTabNumber(e.target.value)}
            placeholder="Табельный номер сотрудника"
          />
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? '⏳' : '🔗 Сгенерировать'}
          </button>
        </form>
        {error && <div className="alert alert-error">{error}</div>}

        {generated && (
          <div className="selfaudit-generated">
            <p>✅ Ссылка создана (действует 24ч):</p>
            <div className="selfaudit-link-row">
              <code>{fullUrl(generated.token)}</code>
              <button className="btn btn-small btn-primary" onClick={() => copyLink(generated.token)}>
                📋 Копировать
              </button>
            </div>
            <p className="form-text">Отправьте сотруднику — он подтвердит оборудование с фото</p>
          </div>
        )}
      </div>

      {/* Список ссылок */}
      <h3>📜 Выданные ссылки</h3>
      {links.length === 0 ? (
        <p className="form-text">Ссылок пока не было</p>
      ) : (
        <div className="scan-results-wrapper">
          <table className="scan-results-table">
            <thead>
              <tr>
                <th>Создана</th>
                <th>Действует до</th>
                <th>Статус</th>
                <th>Ссылка</th>
              </tr>
            </thead>
            <tbody>
              {links.map(link => (
                <tr key={link.id}>
                  <td>{formatDateTime(link.created_at)}</td>
                  <td>{formatDateTime(link.expires_at)}</td>
                  <td>{link.is_valid ? '🟢 Действует' : '⚪ Истекла/использована'}</td>
                  <td>
                    <button className="btn btn-small btn-secondary" onClick={() => copyLink(link.token)}>
                      📋 Копировать
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default SelfAuditLinksPanel;
