// Карточка со статистикой: число устройств в статусе.
export default function StatCard({ label, count, color = 'primary' }) {
  return (
    <div className="stat-card">
      <div className={`stat-number text-${color}`}>{count}</div>
      <div className="stat-label">{label}</div>
    </div>
  )
}