import React from 'react';
import { useAuth } from '../hooks/useAuth';
import Header from '../components/layout/Header';

const WarehousePage = () => {
  const { user, logout } = useAuth();

  return (
    <div className="dashboard">
      <Header active="warehouse" />

      <main className="container" style={{ padding: '2rem' }}>
        <div className="empty-state">
          <div className="empty-icon">📦</div>
          <h3>Склад</h3>
          <p>Модуль в разработке</p>
          <p style={{ marginTop: '2rem', color: '#999' }}>
            Здесь будет:<br />
            • Приёмка оборудования<br />
            • Отгрузка в ремонт<br />
            • Утилизация<br />
            • Заявки на пополнение
          </p>
        </div>
      </main>
    </div>
  );
};

export default WarehousePage;
