import { useAuth } from '../../hooks/useAuth';
import { ROLE_META, ROLE_ORDER } from '../../utils/roles';

// Ромашка ролей: распускается при наведении на аватарку (в Header).
// Лепесток на каждую роль, цвет роли — из ROLE_META.
export default function RoleBadges() {
  const { user } = useAuth();
  const roles = user?.roles || [];
  const badges = ROLE_ORDER.filter((code) => roles.includes(code));
  if (!badges.length) return null;

  return (
    <span className="role-flower" aria-hidden="true">
      <span className="flower-center">🔐</span>
      {badges.map((code, i) => {
        const meta = ROLE_META[code];
        const angle = -90 + (360 / badges.length) * i;
        return (
          <span
            key={code}
            className="flower-petal"
            style={{
              '--a': `${angle}deg`,
              transitionDelay: `${i * 40}ms`,
              background: meta.color,
            }}
          >
            {meta.short}
          </span>
        );
      })}
    </span>
  );
}
