import React, { useState } from 'react';
import { useAuth } from '../hooks/useAuth';
import { searchDevices, getDeviceBySerial, getDeviceByTabNumber, getDeviceByArm, massSearchDevices } from '../services/devices';
import DeviceCard from '../components/ui/DeviceCard';
import SearchPanel from '../components/search/SearchPanel';
import DeviceHistory from '../components/device/DeviceHistory';
import MassSearchResults from '../components/search/MassSearchResults';
import LabelPrinterModal from '../components/labels/LabelPrinterModal';
import DashboardStats from '../components/dashboard/DashboardStats';
import '../styles/dashboard.css';

const DashboardPage = () => {
  const { user, logout } = useAuth();
  const [searchQuery, setSearchQuery] = useState('');
  const [searchType, setSearchType] = useState('serial');
  const [isMassSearch, setIsMassSearch] = useState(false);
  const [device, setDevice] = useState(null);
  const [armDevices, setArmDevices] = useState([]);
  const [massResults, setMassResults] = useState(null);
  const [selectedDevice, setSelectedDevice] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showHistory, setShowHistory] = useState(false);
  const [showLabelPrinter, setShowLabelPrinter] = useState(false);

  const handleSearch = async () => {
    if (!searchQuery.trim()) {
      setError('Введите поисковый запрос');
      return;
    }

    setLoading(true);
    setError(null);
    setDevice(null);
    setArmDevices([]);
    setMassResults(null);
    setSelectedDevice(null);

    try {
      if (isMassSearch) {
        // Массовый поиск
        const values = searchQuery
          .split(/[\n,]+/)
          .map(v => v.trim())
          .filter(v => v);
        
        if (values.length === 0) {
          setError('Введите хотя бы одно значение');
          setLoading(false);
          return;
        }
        
        const result = await massSearchDevices(values, searchType);
        setMassResults(result);
      } else {
        // Обычный поиск
        let result;
        
        switch (searchType) {
          case 'serial':
            result = await getDeviceBySerial(searchQuery);
            if (result) {
              if (result.serial_number) {
                setDevice(result);
                if (result.arm) {
                  const armDevices = await searchDevices({ arm: result.arm });
                  setArmDevices(armDevices.filter(d => d.serial_number !== result.serial_number));
                }
              } else if (result.results) {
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
                <a href="/dashboard" className="nav-link active">🏠 Главная</a>
                <a href="/documents" className="nav-link">📄 Документы</a>
                <a href="/dismissals" className="nav-link">👋 Увольнения</a>
                <a href="/inventory" className="nav-link">🔫 Инвентаризация</a>
                <a href="/warehouse" className="nav-link">📦 Склад</a>
                <a href="/analytics" className="nav-link">📊 Аналитика</a>
                <button className="nav-link nav-link-button" onClick={() => setShowLabelPrinter(true)}>
                  🏷️ Печать наклеек
                </button>
              </nav>
            </div>
            <div className="col-12 col-md-auto">
              <div className="header-user">
                {/* Уведомления */}
                <button className="btn-icon" title="Уведомления">
                  🔔
                  <span className="badge-notification">3</span>
                </button>
                
                {/* Профиль */}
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
          {/* Mobile menu */}
          <div className="row d-md-none mt-2">
            <div className="col-12">
              <nav className="header-nav-mobile">
                <a href="/dashboard" className="nav-link-mobile active">🏠 Главная</a>
                <a href="/documents" className="nav-link-mobile">📄 Документы</a>
                <a href="/dismissals" className="nav-link-mobile">👋 Увольнения</a>
                <a href="/inventory" className="nav-link-mobile">🔫 Инвентаризация</a>
                <a href="/warehouse" className="nav-link-mobile">📦 Склад</a>
                <a href="/analytics" className="nav-link-mobile">📊 Аналитика</a>
                <button className="nav-link-mobile nav-link-mobile-button" onClick={() => setShowLabelPrinter(true)}>
                  🏷️ Печать наклеек
                </button>
              </nav>
            </div>
          </div>
        </div>
      </header>

      {/* Dashboard Statistics */}
      <div className="container-fluid" style={{ padding: '1rem 2rem' }}>
        <DashboardStats compact={true} />
      </div>

      {/* Main Content */}
      <div className="dashboard-content container-fluid">
        <div className="row">
          {/* Left Panel - Search */}
          <aside className="col-12 col-lg-4 col-xl-3">
            <div className="search-panel">
              <h2 className="panel-title">Поиск устройства</h2>
              
              {/* Чекбокс массового поиска */}
              <div className="mass-search-toggle">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={isMassSearch}
                    onChange={(e) => {
                      setIsMassSearch(e.target.checked);
                      setSearchQuery('');
                      setMassResults(null);
                    }}
                  />
                  <span className="checkbox-text">🔍 Массовый поиск</span>
                </label>
              </div>
              
              <SearchPanel
                searchQuery={searchQuery}
                setSearchQuery={setSearchQuery}
                searchType={searchType}
                setSearchType={setSearchType}
                onSearch={handleSearch}
                loading={loading}
                isMassSearch={isMassSearch}
              />
            </div>
          </aside>

          {/* Right Panel - Information */}
          <main className="col-12 col-lg-8 col-xl-9">
            <div className="information-panel">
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

              {/* Массовый поиск — таблица результатов */}
              {massResults && (
                <MassSearchResults
                  results={massResults}
                  onDeviceSelect={(device) => {
                    setSelectedDevice(device);
                    setDevice(device);
                    if (device.arm) {
                      searchDevices({ arm: device.arm })
                        .then(devices => {
                          setArmDevices(devices.filter(d => d.serial_number !== device.serial_number));
                        })
                        .catch(err => console.error('Ошибка загрузки АРМ:', err));
                    }
                  }}
                />
              )}

              {/* Обычный поиск — карточка устройства */}
              {!massResults && !loading && !device && armDevices.length === 0 && !error && (
                <div className="empty-state">
                  <div className="empty-icon">🔍</div>
                  <h3>Начните поиск</h3>
                  <p>Введите серийный номер, табельный номер или наименование АРМ</p>
                </div>
              )}

              {!massResults && device && (
                <DeviceCard
                  device={device}
                  armDevices={armDevices}
                  onDeviceSelect={handleDeviceSelect}
                  onShowHistory={() => setShowHistory(true)}
                  onPrintLabels={() => setShowLabelPrinter(true)}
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
            </div>
          </main>
        </div>
      </div>

      {/* History Modal */}
      {showHistory && device && (
        <DeviceHistory
          device={device}
          onClose={() => setShowHistory(false)}
        />
      )}

      {/* Label Printer Modal */}
      {showLabelPrinter && (
        <LabelPrinterModal
          devices={[device, ...armDevices]}
          onClose={() => setShowLabelPrinter(false)}
        />
      )}

      {/* Footer */}
      <footer className="dashboard-footer">
        <div className="container-fluid">
          <div className="row">
            <div className="col-12 col-md-6">
              <span>© 2026 УПП ДППСИС</span>
            </div>
            <div className="col-12 col-md-6 text-md-end">
              <span>Версия 1.0.0</span>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default DashboardPage;
