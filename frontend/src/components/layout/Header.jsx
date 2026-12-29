// Общая шапка всех страниц: логотип, навигация, уведомления, профиль с бейджами ролей, выход.
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';
import RoleBadges from './RoleBadges';

const NAV_ITEMS = [
  { key: 'dashboard', href: '/dashboard', label: '🏠 Главная' },
  { key: 'devices', href: '/devices', label: '🖥️ Устройства' },
  { key: 'documents', href: '/documents', label: '📄 Документы' },
  { key: 'dismissals', href: '/dismissals', label: '👋 Увольнения' },
  { key: 'inventory', href: '/inventory', label: '📋 Инвентаризация' },
  { key: 'warehouse', href: '/warehouse', label: '📦 Склад' },
  { key: 'analytics', href: '/analytics', label: '📊 Аналитика' },
];

export default function Header({ active, onPrintLabels }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handlePrint = () => {
    if (onPrintLabels) onPrintLabels();
    else navigate('/dashboard?print=1');
  };

  return (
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
              {NAV_ITEMS.map((item) => (
                <a key={item.key} href={item.href} className={`nav-link ${active === item.key ? 'active' : ''}`}>
                  {item.label}
                </a>
              ))}
              <button className="nav-link nav-link-button" onClick={handlePrint}>
                🏷️ Печать наклеек
              </button>
            </nav>
          </div>
          <div className="col-12 col-md-auto">
            <div className="header-user">
              <button className="btn-icon" title="Уведомления">
                🔔
                <span className="badge-notification">3</span>
              </button>

              <div className="user-profile">
                <Link to="/profile" className="user-avatar-link" title="Профиль">
                  <div className="user-avatar">
                    {user?.full_name?.charAt(0) || user?.username?.charAt(0) || '👤'}
                  </div>
                  <RoleBadges />
                </Link>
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
              {NAV_ITEMS.map((item) => (
                <a key={item.key} href={item.href} className={`nav-link-mobile ${active === item.key ? 'active' : ''}`}>
                  {item.label}
                </a>
              ))}
              <button className="nav-link-mobile nav-link-mobile-button" onClick={handlePrint}>
                🏷️ Печать наклеек
              </button>
            </nav>
          </div>
        </div>
      </div>
    </header>
  );
}
