# invTech — Система учёта IT-оборудования

## О проекте
Веб-система учёта IT-оборудования для организации. Учёт оборудования через полный жизненный цикл: NEW → PVH (склад) → ASSIGNED (у сотрудника) → REPAIR → WRITE_OFF → WRITTEN_OFF.

## Стек
- **Backend:** Django 5.2.16 + DRF 3.17 + PostgreSQL 15 + Celery 5.4 + Redis 7
- **Frontend:** React 18.3 + Vite 5 + Bootstrap 5 + Axios
- **Auth:** JWT (SimpleJWT) + вход по сертификату ЭЦП (CryptoPro)
- **Docker:** 5 сервисов (web, worker, beat, db, redis)

## Структура apps
| App | Назначение |
|-----|------------|
| `userapp` | Custom User (tab_number, is_admin, is_mol, certificate_serial) |
| `devices` | Оборудование (serial_number, inventory_number, type, status, mol, assigned_to, location) |
| `locationapp` | Адреса (city/street/building/floor/place) |
| `docapp` | Акты передачи/списания + подписание (ЭЦП или токен email) |
| `inventoryapp` | Инвентаризация — сканирование штрихкодов, сверка с БД (green/yellow/red) |
| `notificationapp` | Уведомления in-app + email (11 типов) |
| `certapp` | Парсинг X.509 сертификатов, auth backend по certificate_serial |
| `taskapp` | Celery tasks (email, проверка паролей 90 дней, дедлайны подписания) |

## Основные endpoints
- `/api/devices/` — CRUD + assign/return/change_status + поиск по serial/inventory/ARM/user
- `/api/documents/` — создание, подписание MOL, внешнее по токену, загрузка сканов
- `/api/inventory/` — сессии, сканирование, результаты, экспорт/импорт Excel
- `/api/notifications/` — CRUD + unread/mark_read
- `/api/users/me/` — профиль текущего пользователя
- `/admin/` — Django admin

## Запуск
```bash
# Порты: PostgreSQL=5434, Redis=6380 (локальные 5432/6379 заняты)
docker compose up -d
# Миграции (если нужна чистая база):
docker compose run --rm web python manage.py migrate
# Суперпользователь:
docker compose exec web python manage.py shell -c "
from userapp.models import User
User.objects.create_superuser(username='admin', email='admin@test.local', password='admin123', tab_number='00000001', is_admin=True, is_mol=True)
"
# Фронтенд:
cd frontend && npm run dev
```

## Доступ
- Admin: http://localhost:8000/admin/ — `admin` / `admin123`
- Frontend: http://localhost:5173/
- API: http://localhost:8000/api/ (JWT auth)

## Важные особенности
- Фронтенд — MVP (login + dashboard), большинство API не покрыто UI
- Инвентаризация — на Django-шаблонах (session auth, не JWT)
- django-simple-history для аудита Device и User
- CryptoPro ЭЦП интеграция для подписания документов
- Celery Beat: проверка паролей (ежедневно 09:00 MSK), дедлайны подписания (ежечасно)

## Известные проблемы (требуют решения)
1. ALLOWED_HOSTS пустой — production неработоспособен
2. SECRET_KEY слабый ("TestProject")
3. Нет пагинации — list-endpoints возвращают ВСЕ записи
4. Dockerfile на runserver — нужен gunicorn для production
5. CORS не настроен
6. Бизнес-логика во views (change_status, assign, signing) — нужно выносить в services
7. N+1 запросы (history устройств, session_stats)
8. Дубликаты permission-классов (docapp vs devices)
9. Мёртвый код (3 urls.py не подключены, 2 сериализатора не используются)

## Контекст разработки
- Проект находится в активной разработке
- Модуль сканирования (inventoryapp) должен иметь функционал как в ScanInvent (Access-проект)
- Пользователь — не программист, общается на русском в неформальном стиле
