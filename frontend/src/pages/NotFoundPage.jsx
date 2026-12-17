// 404 — страница не найдена.
import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <div className="notfound">
      <h1>404</h1>
      <p>Страница не найдена.</p>
      <Link to="/dashboard" className="btn btn-primary">
        На главную
      </Link>
    </div>
  )
}