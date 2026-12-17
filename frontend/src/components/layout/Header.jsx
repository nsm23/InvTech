// Шапка: логотип, ссылка на дашборд, имя пользователя и выход.
import { Link } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'
import { fullNameOrLogin } from '../../utils/format'

export default function Header() {
  const { user, logout } = useAuth()

  return (
    <nav className="navbar navbar-expand navbar-dark app-navbar">
      <div className="container-fluid">
        <Link to="/dashboard" className="navbar-brand app-brand">
          invTech
        </Link>
        <ul className="navbar-nav me-auto">
          <li className="nav-item">
            <Link to="/dashboard" className="nav-link">
              Устройства
            </Link>
          </li>
        </ul>
        <div className="d-flex align-items-center gap-2">
          <span className="navbar-text app-user">{user ? fullNameOrLogin(user) : ''}</span>
          <button type="button" className="btn btn-sm btn-outline-light" onClick={logout}>
            Выход
          </button>
        </div>
      </div>
    </nav>
  )
}