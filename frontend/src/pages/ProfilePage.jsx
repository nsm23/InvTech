import React, { useState, useEffect } from 'react';
import { useAuth } from '../hooks/useAuth';
import { getMe, getMyStats, changePassword } from '../services/users';
import Header from '../components/layout/Header';
import { ROLE_META } from '../utils/roles';

// Та же политика, что на backend: 12+ символов, все классы
const strengthError = (pwd) => {
  if (pwd.length < 12) return 'Пароль — минимум 12 символов';
  if (!/\p{Lu}/u.test(pwd)) return 'Добавьте заглавные буквы';
  if (!/\p{Ll}/u.test(pwd)) return 'Добавьте строчные буквы';
  if (!/\p{Nd}/u.test(pwd)) return 'Добавьте цифры';
  if (!/[^\p{L}\p{N}]/u.test(pwd)) return 'Добавьте спецсимволы (!@#$%...)';
  return null;
};

const ProfilePage = () => {
  const { user } = useAuth();
  const [profile, setProfile] = useState(null);
  const [stats, setStats] = useState(null);
  const [showPasswordForm, setShowPasswordForm] = useState(false);
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwError, setPwError] = useState(null);
  const [pwSuccess, setPwSuccess] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    loadProfile();
    loadStats();
  }, []);

  const loadProfile = async () => {
    try {
      setProfile(await getMe());
    } catch {
      setProfile(null);
    }
  };

  const loadStats = async () => {
    try {
      setStats(await getMyStats());
    } catch {
      setStats(null);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPwError(null);
    setPwSuccess(false);
    const err = strengthError(newPassword);
    if (err) {
      setPwError(err);
      return;
    }
    setSaving(true);
    try {
      await changePassword(oldPassword, newPassword, confirmPassword);
      setPwSuccess(true);
      setOldPassword('');
      setNewPassword('');
      setConfirmPassword('');
      loadProfile();
    } catch (err) {
      setPwError(err.response?.data?.error || 'Ошибка смены пароля');
    } finally {
      setSaving(false);
    }
  };

  const p = profile || user;
  const passwordAgeDays = p?.password_changed_at
    ? Math.floor((Date.now() - new Date(p.password_changed_at).getTime()) / 86400000)
    : null;
  const daysLeft = passwordAgeDays !== null ? 90 - passwordAgeDays : null;

  const statTiles = stats ? [
    { icon: '🖥️', label: 'Устройств как МОЛ', value: stats.devices_mol },
    { icon: '💻', label: 'Закреплено за мной', value: stats.devices_assigned },
    { icon: '📄', label: 'Создано документов', value: stats.documents_created },
    { icon: '✍️', label: 'Подписано мной', value: stats.documents_signed },
    { icon: '⏳', label: 'Ждут моей подписи', value: stats.documents_pending },
  ] : [];

  return (
    <div className="dashboard">
      <Header active="profile" />
      <div className="container-fluid profile-container">
        <h1 className="page-title">👤 Профиль</h1>

        <div className="profile-card profile-identity">
          <div className="user-avatar profile-avatar">
            {p?.full_name?.charAt(0) || p?.username?.charAt(0) || '👤'}
          </div>
          <div className="profile-identity-text">
            <p className="profile-name">{p?.full_name || p?.username}</p>
            <p className="profile-sub">@{p?.username} · табельный {p?.tab_number || '—'}</p>
            <div className="profile-roles">
              {(p?.roles || []).length > 0 ? (
                (p?.roles || []).map((code) => (
                  <span
                    key={code}
                    className="profile-role-pill"
                    style={{ background: (ROLE_META[code] || {}).color || '#90A4AE' }}
                  >
                    {(ROLE_META[code] || {}).title || code}
                  </span>
                ))
              ) : (
                <p className="profile-sub">Роли не назначены</p>
              )}
            </div>
          </div>
        </div>

        <div className="profile-grid">
          <div className="profile-card">
            <h2>🪪 Личные данные</h2>
            <ul className="profile-fields">
              <li><span>Должность</span><strong>{p?.position || '—'}</strong></li>
              <li><span>Подразделение</span><strong>{p?.department || '—'}</strong></li>
              <li><span>Email</span><strong>{p?.email || '—'}</strong></li>
              <li><span>Сертификат ЭЦП</span><strong>{p?.certificate_serial || 'не привязан'}</strong></li>
              <li><span>В системе с</span><strong>{p?.date_joined ? new Date(p.date_joined).toLocaleDateString('ru-RU') : '—'}</strong></li>
            </ul>

            <button
              className="btn btn-small btn-secondary profile-password-btn"
              onClick={() => { setShowPasswordForm(!showPasswordForm); setPwError(null); setPwSuccess(false); }}
            >
              {showPasswordForm ? '🔼 Скрыть форму' : '🔑 Сменить пароль'}
            </button>

            {showPasswordForm && (
              <form onSubmit={handleChangePassword} className="profile-password-form">
                {daysLeft !== null && (
                  <p className={`password-age ${daysLeft <= 14 ? 'warn' : ''}`}>
                    {daysLeft > 0
                      ? `Пароль действует ещё ${daysLeft} дн. (политика — 90 дней)`
                      : '⚠️ Пароль просрочен — смените его'}
                  </p>
                )}
                <div className="form-group">
                  <label>Текущий пароль</label>
                  <input type="password" className="form-control" value={oldPassword}
                    onChange={(e) => setOldPassword(e.target.value)} required />
                </div>
                <div className="form-group">
                  <label>Новый пароль</label>
                  <input type="password" className="form-control" value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)} required minLength={12}
                    placeholder="12+ символов: большие, маленькие, цифры, спецсимволы" />
                </div>
                <div className="form-group">
                  <label>Повторите новый пароль</label>
                  <input type="password" className="form-control" value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)} required minLength={12} />
                </div>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? '⏳ Сохранение...' : '🔑 Сменить пароль'}
                </button>
                {pwError && <div className="alert alert-error">{pwError}</div>}
                {pwSuccess && <p className="password-age ok">✅ Пароль изменён</p>}
              </form>
            )}
          </div>

          <div className="profile-card">
            <h2>📊 Моя статистика</h2>
            {stats ? (
              <div className="stats-grid">
                {statTiles.map((t) => (
                  <div key={t.label} className="stat-tile">
                    <span className="stat-icon">{t.icon}</span>
                    <span className="stat-value">{t.value}</span>
                    <span className="stat-label">{t.label}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="profile-sub">Загрузка статистики...</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ProfilePage;
