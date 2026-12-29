// Маршруты приложения: / → логин, /dashboard → главная (только с токеном).
import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './hooks/useAuth'
import LoginPage from './pages/LoginPage'
import DashboardPage from './pages/DashboardPage'
import DismissalsPage from './pages/DismissalsPage'
import InventoryPage from './pages/InventoryPage'
import WarehousePage from './pages/WarehousePage'
import ProfilePage from './pages/ProfilePage'
import AnalyticsPage from './pages/AnalyticsPage'
import DocumentsPage from './pages/DocumentsPage'
import DevicesPage from './pages/DevicesPage'
import SignPage from './pages/SignPage'
import SelfAuditPage from './pages/SelfAuditPage'
import NotFoundPage from './pages/NotFoundPage'

function Protected({ children }) {
  const { isAuthenticated } = useAuth()
  if (!isAuthenticated) return <Navigate to="/" replace />
  return children
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LoginPage />} />
      <Route
        path="/dashboard"
        element={
          <Protected>
            <DashboardPage />
          </Protected>
        }
      />
      <Route
        path="/dismissals"
        element={
          <Protected>
            <DismissalsPage />
          </Protected>
        }
      />
      <Route
        path="/inventory"
        element={
          <Protected>
            <InventoryPage />
          </Protected>
        }
      />
      <Route
        path="/warehouse"
        element={
          <Protected>
            <WarehousePage />
          </Protected>
        }
      />
      <Route
        path="/profile"
        element={
          <Protected>
            <ProfilePage />
          </Protected>
        }
      />
      <Route
        path="/analytics"
        element={
          <Protected>
            <AnalyticsPage />
          </Protected>
        }
      />
      <Route
        path="/documents"
        element={
          <Protected>
            <DocumentsPage />
          </Protected>
        }
      />
      <Route
        path="/devices"
        element={
          <Protected>
            <DevicesPage />
          </Protected>
        }
      />
      {/* Самоинвентаризация и подписание по ссылке — публичные, без авторизации */}
      <Route path="/self-audit" element={<SelfAuditPage />} />
      <Route path="/self-audit/:token" element={<SelfAuditPage />} />
      <Route path="/sign/:token" element={<SignPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}