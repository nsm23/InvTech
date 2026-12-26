import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { startSelfAudit, getSelfAuditSession, submitSelfAudit } from '../services/selfAudit';
import '../styles/selfaudit.css';

const MAX_PHOTO_MB = 5;

const SelfAuditPage = () => {
  const { token } = useParams();
  const navigate = useNavigate();
  const [tabNumber, setTabNumber] = useState('');
  const [session, setSession] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (token) loadSession();
  }, [token]);

  const loadSession = async () => {
    setLoading(true);
    try {
      const data = await getSelfAuditSession(token);
      setSession(data);
    } catch (err) {
      setError(err.response?.data?.error || 'Ссылка недействительна');
    } finally {
      setLoading(false);
    }
  };

  // Шаг 1: ввод табельного → генерация ссылки
  const handleStart = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const data = await startSelfAudit(tabNumber.trim());
      navigate(`/self-audit/${data.token}`);
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка');
    } finally {
      setLoading(false);
    }
  };

  if (loading && !session) {
    return <div className="selfaudit-loading"><div className="spinner"></div><p>Загрузка...</p></div>;
  }

  // Ошибка ссылки (только когда есть токен)
  if (error && !session && token) {
    return (
      <div className="selfaudit-page">
        <div className="selfaudit-card">
          <h1>📱 Самоинвентаризация</h1>
          <div className="alert alert-error">{error}</div>
          <button className="btn btn-primary" onClick={() => { setError(null); setSession(null); navigate('/self-audit'); }}>
            ← Новая ссылка
          </button>
        </div>
      </div>
    );
  }

  // Шаг 1: нет токена — ввод табельного
  if (!token) {
    return (
      <div className="selfaudit-page">
        <div className="selfaudit-card">
          <h1>📱 Самоинвентаризация</h1>
          <p>Введите свой табельный номер — получите ссылку для подтверждения оборудования</p>
          <form onSubmit={handleStart}>
            <input
              type="text" className="form-control" required
              value={tabNumber}
              onChange={(e) => setTabNumber(e.target.value)}
              placeholder="Табельный номер (8 цифр)"
              autoFocus
            />
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? '⏳' : '🔗 Получить ссылку'}
            </button>
          </form>
          {error && <div className="alert alert-error">{error}</div>}

          <div className="selfaudit-instructions">
            <h2>📖 Как пройти самоинвентаризацию</h2>
            <ol>
              <li>🔢 Введите свой табельный номер и получите личную ссылку — она действует 24 часа.</li>
              <li>📱 Откройте ссылку — увидите оборудование, которое числится за вами.</li>
              <li>📷 Сфотографируйте каждое устройство: 2–3 фото до {MAX_PHOTO_MB} МБ — общий вид во включённом состоянии и чтобы был виден серийный номер.</li>
              <li>✅ Нажмите «Учесть» — комиссия проверит фото и подтвердит наличие.</li>
            </ol>
            <p className="selfaudit-note">
              Если комиссия отклонит фото — можно отправить заново. Фото хранятся 24 месяца.
              Ссылку можно получить не чаще одного раза в сутки.
            </p>
          </div>
        </div>
      </div>
    );
  }

  // Шаг 2: оборудование + фото
  return (
    <div className="selfaudit-page">
      <div className="selfaudit-header">
        <h1>📱 Самоинвентаризация</h1>
        {session?.employee && (
          <p>👤 <strong>{session.employee.full_name}</strong> ({session.employee.tab_number}){session.employee.position ? ` — ${session.employee.position}` : ''}</p>
        )}
      </div>

      {session?.devices?.length === 0 && (
        <div className="selfaudit-card"><p>За вами не числится оборудование ✅</p></div>
      )}

      <div className="selfaudit-devices">
        {session?.devices?.map(device => (
          <DevicePhotoCard
            key={device.id}
            device={device}
            token={token}
            tabNumber={session.employee.tab_number}
            result={session.results?.find(r => r.device_id === device.id)}
            onSubmitted={loadSession}
          />
        ))}
      </div>
    </div>
  );
};

const DevicePhotoCard = ({ device, token, tabNumber, result, onSubmitted }) => {
  const [files, setFiles] = useState([]);
  const [previewUrls, setPreviewUrls] = useState([]);
  const [sending, setSending] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState(null);

  // Синхронизация с результатом с сервера
  useEffect(() => {
    setDone(result?.status === 'PENDING' || result?.status === 'VERIFIED');
  }, [result?.status]);

  // Превью: object URL освобождаются при смене файлов / размонтировании
  useEffect(() => {
    const urls = files.map((f) => URL.createObjectURL(f));
    setPreviewUrls(urls);
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [files]);

  const handleFiles = (e) => {
    const selected = Array.from(e.target.files).slice(0, 3);
    const tooBig = selected.filter((f) => f.size > MAX_PHOTO_MB * 1024 * 1024);
    if (tooBig.length) {
      setError(`Фото больше ${MAX_PHOTO_MB} МБ: ${tooBig.map((f) => f.name).join(', ')}`);
    } else {
      setError(null);
    }
    setFiles(selected.filter((f) => f.size <= MAX_PHOTO_MB * 1024 * 1024));
  };

  const handleSubmit = async () => {
    if (files.length < 2) { setError('Минимум 2 фото'); return; }
    setSending(true);
    setError(null);
    try {
      await submitSelfAudit(token, device.id, tabNumber, files);
      setDone(true);
      onSubmitted?.();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка отправки');
    } finally {
      setSending(false);
    }
  };

  const statusBadge = result?.status === 'VERIFIED' ? '✅ Учтено комиссией'
    : result?.status === 'REJECTED' ? '❌ Не учтено — можно отправить заново'
    : done ? '🕐 Отправлено на проверку' : null;

  return (
    <div className={`selfaudit-device ${done ? 'done' : ''}`}>
      <div className="selfaudit-device-info">
        <h3>{device.name}</h3>
        <p className="code">SN: {device.serial_number}{device.inventory_number ? ` | INV: ${device.inventory_number}` : ''}</p>
        <p className="type">{device.type}</p>
        {statusBadge && <span className="selfaudit-status">{statusBadge}</span>}
        {result?.status === 'REJECTED' && result?.rejection_reason && (
          <p className="rejection-reason">Причина: {result.rejection_reason}</p>
        )}
      </div>

      {!done && (
        <div className="selfaudit-photo-zone">
          <label className="photo-upload-label">
            📷 Загрузить фото (2–3 шт, до {MAX_PHOTO_MB} МБ)
            <input type="file" accept="image/*" multiple onChange={handleFiles} hidden />
          </label>
          <div className="photo-previews">
            {previewUrls.map((url, i) => (
              <img key={url} src={url} alt={`фото ${i + 1}`} />
            ))}
          </div>
          <div className="photo-count">Загружено: {files.length}/3 (минимум 2)</div>
          <button
            className="btn btn-success"
            disabled={files.length < 2 || sending}
            onClick={handleSubmit}
          >
            {sending ? '⏳ Отправка...' : '✅ Учесть'}
          </button>
          {error && <div className="alert alert-error">{error}</div>}
        </div>
      )}
    </div>
  );
};

export default SelfAuditPage;
