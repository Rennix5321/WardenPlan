# WanderPlan — Планировщик путешествий

## Запуск через Docker (все три сервиса разом)

```cmd
cd tripplanner

# 1. Создать .env
copy .env.example .env
# Открыть .env и вписать SMTP данные

# 2. Запустить
docker compose up --build
```

| Сервис | Адрес |
|--------|-------|
| Приложение | http://localhost:3000 |
| API документация | http://localhost:8000/docs |
| База данных | localhost:5432 |

```cmd
# Остановить
docker compose down

# Полностью очистить (удалить БД тоже)
docker compose down -v
```

---

## Демо-аккаунты

| Email | Пароль | Роль |
|-------|--------|------|
| demo@wanderplan.ru | demo123 | Владелец путешествий |
| mikhail@example.com | pass123 | Редактор поездки «Тоскана» |

> Эти аккаунты работают в HTML-версии (localStorage). При входе через бэкенд нужно зарегистрироваться.

---

## Настройка почты (.env)

```env
SECRET_KEY=любая-строка-от-32-символов
FRONTEND_URL=http://localhost:3000
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=ваш@gmail.com
SMTP_PASSWORD=пароль_приложения_16_символов_без_пробелов
EMAIL_FROM=ваш@gmail.com
```

**Пароль приложения Gmail:**
1. myaccount.google.com → Безопасность → Двухэтапная аутентификация (включить)
2. Безопасность → Пароли приложений → создать → скопировать 16 символов без пробелов

---

## Совместное редактирование (демонстрация)

1. Chrome: войти как `demo@wanderplan.ru` → открыть «Тоскана»
2. Firefox (или режим инкогнито): войти как `mikhail@example.com` → та же поездка
3. Михаил добавляет точку → F5 в Chrome → изменения видны

---

## Структура

```
tripplanner/
├── frontend/
│   ├── tripplanner.html   # SPA — всё приложение
│   ├── nginx.conf         # раздача HTML + проксирование /api/
│   └── Dockerfile
├── backend/
│   ├── main.py            # FastAPI + роутеры
│   ├── database.py        # SQLAlchemy сессии
│   ├── models/models.py   # ORM модели
│   ├── schemas/schemas.py # Pydantic схемы
│   ├── routers/           # auth, trips, waypoints, participants, users
│   ├── services/          # auth_service, email_service
│   ├── sql/init.sql       # триггеры и ограничения БД
│   ├── requirements.txt
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```
