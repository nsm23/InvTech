import React, { useState } from 'react';
import { useAuth } from '../hooks/useAuth';
import { searchDevices, getDeviceBySerial, getDeviceByTabNumber, getDeviceByArm } from '../services/devices';
import DeviceCard from '../components/ui/DeviceCard';
import SearchPanel from '../components/search/SearchPanel';
import DeviceHistory from '../components/device/DeviceHistory';
import '../styles/dashboard.css';

const DashboardPage = () => {
  const { user, logout } = useAuth();
  const [searchQuery, setSearchQuery] = useState('');
  const [searchType, setSearchType] = useState('serial');
  const [device, setDevice] = useState(null);
  const [armDevices, setArmDevices] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showHistory, setShowHistory] = useState(false);

  const handleSearch = async () => {
    if (!searchQuery.trim()) {
      setError('Введите поисковый запрос');
      return;
    }

    setLoading(true);
    setError(null);
    setDevice(null);
    setArmDevices([]);

    try {
      let result;
      
      switch (searchType) {
        case 'serial':
          result = await getDeviceBySerial(searchQuery);
          if (result) {
            // Если вернулся один объект — показываем карточку
            if (result.serial_number) {
              setDevice(result);
              if (result.arm) {
                const armDevices = await searchDevices({ arm: result.arm });
                setArmDevices(armDevices.filter(d => d.serial_number !== result.serial_number));
              }
            }
            // Если вернулся список — показываем список
            else if (result.results) {
              setArmDevices(result.results);
              if (result.results.length === 1) {
                setDevice(result.results[0]);
              }
            }
          } else {
            setError('Устройство не найдено');
          }
          break;
          
        case 'tab':
          result = await getDeviceByTabNumber(searchQuery);
          if (result && result.results && result.results.length > 0) {
            setArmDevices(result.results);
            if (result.results.length === 1) {
              setDevice(result.results[0]);
            }
          } else {
            setError('Устройства не найдены');
          }
          break;
          
        case 'arm':
          result = await getDeviceByArm(searchQuery);
          if (result && result.results && result.results.length > 0) {
            setArmDevices(result.results);
            setDevice(result.results[0]);
          } else {
            setError('АРМ не найден');
          }
          break;
          
        default:
          setError('Неизвестный тип поиска');
      }
    } catch (err) {
      setError(err.message || 'Ошибка поиска');
    } finally {
      setLoading(false);
    }
  };

  const handleDeviceSelect = (selectedDevice) => {
    setDevice(selectedDevice);
    if (selectedDevice.arm) {
      searchDevices({ arm: selectedDevice.arm })
        .then(devices => {
          setArmDevices(devices.filter(d => d.serial_number !== selectedDevice.serial_number));
        })
        .catch(err => console.error('Ошибка загрузки АРМ:', err));
    }
  };

  return (
    <div className="dashboard">
      {/* Header */}
      <header className="dashboard-header">
        <div className="header-left">
          <h1 className="logo">УПП ДППСИС</h1>
          <span className="subtitle">Система учёта оборудования</span>
        </div>
        <nav className="header-nav">
          <a href="/documents" className="nav-link">Документы</a>
          <a href="/analytics" className="nav-link">Аналитика</a>
          <a href="/inventory" className="nav-link">Инвентаризация</a>
        </nav>
        <div className="header-user">
          <span className="user-name">{user?.full_name || user?.username}</span>
          <button className="btn-logout" onClick={logout}>
            Выход
          </button>
        </div>
      </header>

      {/* Main Content */}
      <div className="dashboard-content">
        {/* Left Panel - Search */}
        <aside className="search-panel">
          <h2 className="panel-title">Поиск устройства</h2>
          <SearchPanel
            searchQuery={searchQuery}
            setSearchQuery={setSearchQuery}
            searchType={searchType}
            setSearchType={setSearchType}
            onSearch={handleSearch}
            loading={loading}
          />
        </aside>

        {/* Right Panel - Information */}
        <main className="information-panel">
          {error && (
            <div className="alert alert-error">
              {error}
            </div>
          )}

          {loading && (
            <div className="loading">
              <div className="spinner"></div>
              <p>Загрузка...</p>
            </div>
          )}

          {!loading && !device && armDevices.length === 0 && !error && (
            <div className="empty-state">
              <div className="empty-icon">🔍</div>
              <h3>Начните поиск</h3>
              <p>Введите серийный номер, табельный номер или наименование АРМ</p>
            </div>
          )}

          {device && (
            <DeviceCard
              device={device}
              armDevices={armDevices}
              onDeviceSelect={handleDeviceSelect}
              onShowHistory={() => setShowHistory(true)}
            />
          )}

          {!device && armDevices.length > 0 && (
            <div className="devices-list">
              <h3>Найдено устройств: {armDevices.length}</h3>
              {armDevices.map(d => (
                <div
                  key={d.serial_number}
                  className="device-item"
                  onClick={() => handleDeviceSelect(d)}
                >
                  <div className="device-type">{d.device_type_display}</div>
                  <div className="device-name">{d.name}</div>
                  <div className="device-serial">{d.serial_number}</div>
                </div>
              ))}
            </div>
          )}
        </main>
      </div>

      {/* History Modal */}
      {showHistory && device && (
        <DeviceHistory
          device={device}
          onClose={() => setShowHistory(false)}
        />
      )}

      {/* Footer */}
      <footer className="dashboard-footer">
        <span>© 2026 УПП ДППСИС</span>
        <span>Версия 1.0.0</span>
      </footer>
    </div>
  );
};

export default DashboardPage;
