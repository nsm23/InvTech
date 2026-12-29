import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { getSignSession, confirmSign } from '../services/documents';
import '../styles/selfaudit.css';

const SignPage = () => {
  const { token } = useParams();
  const [session, setSession] = useState(null);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getSignSession(token)
      .then(setSession)
      .catch((err) => setError(err.response?.data?.error || 'Ссылка недействительна'))
      .finally(() => setLoading(false));
  }, [token]);

  const handleSign = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await confirmSign(token);
      setDone(res.message || 'Документ подписан');
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка подписания');
    } finally {
      setLoading(false);
    }
  };

  if (loading && !session && !done) {
    return <div className="selfaudit-loading"><div className="spinner"></div><p>Загрузка...</p></div>;
  }

  const doc = session?.document;

  return (
    <div className="selfaudit-page">
      <div className="selfaudit-card">
        <h1>✍️ Подписание документа</h1>
        {error && <div className="alert alert-error">{error}</div>}
        {done && <div className="doc-notice">{done}</div>}
        {doc && !done && (
          <>
            <p><strong>{doc.doc_type === 'ACT_TRANSFER' ? 'Акт приёма-передачи' : 'Акт списания'}</strong></p>
            <p>🖥️ {doc.device_name}</p>
            <p className="code">SN: {doc.serial_number}{doc.inventory_number ? ` | INV: ${doc.inventory_number}` : ''}</p>
            <p>👤 {doc.assigned_to_name}</p>
            <button className="btn btn-success" onClick={handleSign} disabled={loading}>
              {loading ? '⏳' : '✅ Подписать'}
            </button>
          </>
        )}
        {!doc && !done && !error && <p>Документ не найден</p>}
      </div>
    </div>
  );
};

export default SignPage;
