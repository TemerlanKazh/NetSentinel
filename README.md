# NetSentinel — HTTP Checker

Десктопное GUI-приложение для проверки доступности HTTP/HTTPS-ресурсов.  
Написано на Python с использованием **tkinter** (GUI) и **requests** (HTTP).

---

## Возможности

| Функция | Описание |
|---------|----------|
| Одиночная проверка | Ввод URL в поле и нажатие **Check** |
| Пакетная проверка | Загрузка списка URL из `.txt`-файла (по одному URL на строку) |
| Выбор HTTP-метода | GET, HEAD, POST, PUT, DELETE, PATCH, OPTIONS |
| Настройка таймаута | От 1 до 120 секунд |
| Просмотр заголовков | Выбор строки в таблице показывает ответные HTTP-заголовки |
| Цветовая индикация | Зелёный — успех, Красный — ошибка |

---

## Структура проекта

```
NetSentinel/
├── main.py                  # Точка входа (tkinter GUI)
├── dashboard.py             # Streamlit-дашборд
├── requirements.txt         # Зависимости
├── README.md
├── checker/
│   ├── __init__.py
│   └── http_checker.py      # Основная логика проверки URL
├── gui/
│   ├── __init__.py
│   └── app.py               # GUI-приложение (tkinter)
└── tests/
    ├── __init__.py
    └── test_http_checker.py  # Юнит-тесты (23 теста)
```

---

## Установка и запуск

### 1. Клонирование / копирование проекта

```bash
cd NetSentinel
```

### 2. Создание виртуального окружения (рекомендуется)

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux / macOS
source venv/bin/activate
```

### 3. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 4. Запуск приложения

**Tkinter GUI:**
```bash
python main.py
```

**Streamlit Dashboard (графики времени отклика):**
```bash
streamlit run dashboard.py
```

---

## Запуск тестов

Тесты не требуют сетевого подключения — все HTTP-вызовы замоканы.

```bash
python -m unittest discover -s tests -v
```

Пример вывода:

```
test_all_fields ... ok
test_defaults ... ok
test_connection_error ... ok
test_custom_timeout ... ok
test_generic_request_exception ... ok
test_invalid_url ... ok
test_response_time_is_positive ... ok
test_server_error ... ok
test_successful_get ... ok
test_successful_head ... ok
test_timeout ... ok
test_unsupported_method ... ok
test_empty_list ... ok
test_passes_timeout_and_method ... ok
test_returns_list_of_results ... ok
test_empty_string ... ok
test_ftp_scheme ... ok
test_just_scheme ... ok
test_missing_scheme ... ok
test_no_netloc ... ok
test_valid_http ... ok
test_valid_https ... ok
test_valid_with_path ... ok
----------------------------------------------------------------------
Ran 23 tests in 0.006s

OK
```

---

## Основные модули

### `checker/http_checker.py`

| Функция / класс | Назначение |
|------------------|-----------|
| `validate_url(url)` | Проверяет корректность URL (наличие схемы `http`/`https` и хоста) |
| `check_url(url, timeout, method)` | Выполняет HTTP-запрос и возвращает `CheckResult` |
| `check_urls(urls, timeout, method)` | Последовательная проверка списка URL |
| `CheckResult` | Dataclass с полями: `url`, `status`, `status_code`, `response_time_ms`, `error_message`, `headers` |
| `Status` | Enum: `OK`, `ERROR`, `TIMEOUT`, `INVALID_URL` |

### `gui/app.py`

Класс `NetSentinelApp` — главное окно приложения:

- Поле ввода URL + кнопка **Check**
- Кнопка **Load URLs from file…** для пакетной проверки
- Таблица результатов (`Treeview`)
- Панель заголовков ответа
- Прогресс-бар при выполнении проверок
- Проверки выполняются в фоновом потоке, GUI не блокируется

---

## Скриншот

После запуска `python main.py` откроется окно:

```
┌──────────────────────────────────────────────────────┐
│  URL: [https://example.com       ] Method:[GET] T:10 │
│  [Check] [Load URLs from file…] [Clear results]  ▓▓ │
│──────────────────────────────────────────────────────│
│  URL              │ Status │ Code │ Time(ms) │ Error │
│  https://example… │   OK   │ 200  │  132.5   │       │
│  https://bad.url  │  ERROR │      │          │ Conn… │
│──────────────────────────────────────────────────────│
│  Response headers:                                   │
│  Content-Type: text/html                             │
│  Server: nginx                                       │
└──────────────────────────────────────────────────────┘
```

---

## Streamlit Dashboard

Интерактивный веб-дашборд с графиками Plotly:

- **📊 Время отклика** — столбчатая диаграмма с линией среднего
- **📈 По замерам** — линейный график динамики при повторных замерах
- **🥧 Статусы** — круговая диаграмма OK / ERROR / TIMEOUT
- **📋 Таблица** — полная таблица всех результатов
- **🔍 Детали по сайту** — выбор конкретного URL и area-график

Настраивается в боковой панели: список URL, HTTP-метод, таймаут, количество замеров.

---

## Требования

- Python 3.10+
- tkinter (входит в стандартную поставку CPython)
- requests ≥ 2.28
- streamlit ≥ 1.30
- plotly ≥ 5.18
- pandas ≥ 2.0

---

## Лицензия

MIT
