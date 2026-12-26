import React, { useState, useEffect } from 'react';
import { useAuth } from '../hooks/useAuth';
import { getCommissions, createCommission, getCampaigns } from '../services/inventory';
import CreateCommissionModal from '../components/inventory/CreateCommissionModal';
import CommissionCard from '../components/inventory/CommissionCard';
import ScanningPanel from '../components/inventory/ScanningPanel';
import CampaignPanel from '../components/inventory/CampaignPanel';
import ArchivePanel from '../components/inventory/ArchivePanel';
import SelfAuditLinksPanel from '../components/inventory/SelfAuditLinksPanel';
import VerificationPanel from '../components/inventory/VerificationPanel';
import Header from '../components/layout/Header';
import '../styles/inventory.css';

const InventoryPage = () => {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState('commissions');
  const [commissions, setCommissions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [activeCampaignId, setActiveCampaignId] = useState(null);

  // Создавать/редактировать комиссии может только AUDITOR (и ADMIN)
  const canManageCommissions = user?.roles?.includes('AUDITOR') || user?.roles?.includes('ADMIN');

  useEffect(() => {
    if (activeTab === 'commissions') {
      loadCommissions();
      loadActiveCampaign();
    }
  }, [activeTab]);

  const loadActiveCampaign = async () => {
    try {
      const data = await getCampaigns();
      const active = (data.results || data).find(c => c.status === 'ACTIVE');
      setActiveCampaignId(active?.id || null);
    } catch (err) {
      console.error('Ошибка загрузки кампании:', err);
    }
  };

  const loadCommissions = async () => {
    setLoading(true);
    try {
      const data = await getCommissions();
      setCommissions(data.results || data);
    } catch (err) {
      console.error('Ошибка загрузки комиссий:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateCommission = async (formData) => {
    await createCommission({ ...formData, campaign: activeCampaignId });
    loadCommissions(); // Перезагружаем список
  };

  const handleEditCommission = () => {
    loadCommissions(); // Перезагружаем список после редактирования
    loadActiveCampaign();
  };

  const tabs = [
    { id: 'commissions', label: '📋 Комиссии', icon: '📋' },
    { id: 'scanning', label: '📋 Сканирование', icon: '📋' },
    { id: 'self-audit', label: '📱 Самоинвентаризация', icon: '📱' },
    { id: 'verification', label: '✅ Проверка', icon: '✅' },
    { id: 'analytics', label: '📊 Аналитика', icon: '📊' },
    { id: 'archive', label: '📁 Архив', icon: '📁' },
  ];

  return (
    <div className="dashboard">
      <Header active="inventory" />

      {/* Main Content */}
      <main className="container inventory-page">
        {/* Tabs */}
        <div className="inventory-tabs">
          {tabs.map(tab => (
            <button
              key={tab.id}
              className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        <div className="tab-content">
          {activeTab === 'commissions' && (
            <div className="tab-panel">
              <CampaignPanel
                canManage={canManageCommissions}
                onCampaignChange={handleEditCommission}
              />
              <div className="panel-header">
                <h2>📋 Комиссии</h2>
                {canManageCommissions && (
                  <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
                    ➕ Создать комиссию
                  </button>
                )}
              </div>

              {loading ? (
                <div className="loading-container">
                  <div className="spinner"></div>
                  <p>Загрузка...</p>
                </div>
              ) : commissions.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-icon">📋</div>
                  <h3>Нет комиссий</h3>
                  <p>Создайте первую комиссию для инвентаризации</p>
                </div>
              ) : (
                <div className="commissions-list">
                  {commissions.map(commission => (
                    <CommissionCard
                      key={commission.id}
                      commission={commission}
                      onEdit={handleEditCommission}
                      canEdit={canManageCommissions}
                    />
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === 'scanning' && (
            <div className="tab-panel">
              <h2>📋 Сканирование</h2>
              <ScanningPanel />
            </div>
          )}

          {activeTab === 'self-audit' && (
            <div className="tab-panel">
              <h2>📱 Самоинвентаризация</h2>
              <SelfAuditLinksPanel />
            </div>
          )}

          {activeTab === 'verification' && (
            <div className="tab-panel">
              <h2>✅ Проверка самоинвентаризации</h2>
              <VerificationPanel />
            </div>
          )}

          {activeTab === 'analytics' && (
            <div className="tab-panel">
              <h2>📊 Аналитика</h2>
              <p>Статистика по инвентаризации</p>
              <div className="analytics-placeholder">
                <p>Здесь будут графики и отчёты</p>
              </div>
            </div>
          )}

          {activeTab === 'archive' && (
            <div className="tab-panel">
              <h2>📁 Архив инвентаризаций</h2>
              <ArchivePanel />
            </div>
          )}
        </div>
      </main>

      {/* Modal */}
      {showCreateModal && (
        <CreateCommissionModal
          onClose={() => setShowCreateModal(false)}
          onCreate={handleCreateCommission}
        />
      )}
    </div>
  );
};

export default InventoryPage;
