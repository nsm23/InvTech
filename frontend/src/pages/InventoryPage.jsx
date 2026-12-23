import React from 'react';
import { useAuth } from '../hooks/useAuth';

const InventoryPage = () => {
  const { user, logout } = useAuth();

  return (
    <div className="dashboard">
      {/* Header */}
      <header className="dashboard-header">
        <div className="container-fluid">
          <div className="row align-items-center">
            <div className="col-12 col-md-auto">
              <div className="header-left">
                <h1 className="logo">УПП ДППСИС</h1>
                <span className="subtitle d-none d-md-inline">Система учёта оборудования</span>
              </div>
            </div>
            <div className="col-12 col-md d-none d-md-block">
              <nav className="header-nav">
                <a href="/dashboard" className="nav-link">🏠 Главная</a>
                <a href="/documents" className="nav-link">📄 Документы</a>
                <a href="/dismissals" className="nav-link">👋 Увольнения</a>
                <a href="/inventory" className="nav-link active">🔫 Инвентаризация</a>
                <a href="/warehouse" className="nav-link">📦 Склад</a>
                <a href="/analytics" className="nav-link">📊 Аналитика</a>
              </nav>
            </div>
            <div className="col-12 col-md-auto">
              <div className="header-user">
                <div className="user-profile">
                  <div className="user-avatar">
                    {user?.full_name?.charAt(0) || user?.username?.charAt(0) || '👤'}
                  </div>
                  <span className="user-name">{user?.full_name || user?.username}</span>
                </div>
                <button className="btn-logout" onClick={logout}>
                  <span className="d-none d-md-inline">Выход</span>
                  <span className="d-md-none">🚪</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </header>

      <main className="container" style={{ padding: '2rem' }}>
        <div className="empty-state">
          <div className="empty-icon">🔫</div>
          <h3>Инвентаризация</h3>
          <p>Модуль в разработке</p>
          <p style={{ marginTop: '2rem', color: '#999' }}>
            Здесь будет:<br />
            • Создание комиссий<br />
            • Сканирование оборудования<br />
            • Самоинвентаризация<br />
            • Аналитика
          </p>
        </div>
      </main>
    </div>
  );
};

export default InventoryPage;
