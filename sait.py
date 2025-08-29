#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
from flask import Flask, request, jsonify, render_template_string, send_from_directory, abort, send_file
from flask_cors import CORS
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import asyncio
from aiogram import Bot, Dispatcher, Router, types, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.types import InputMediaPhoto, InputMediaVideo
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
import aiosqlite
import aiohttp
import json
import threading
import sqlite3
import requests
from datetime import datetime, timedelta
from io import BytesIO
from calendar import monthrange
import os
import atexit
import signal
import sys

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger()

# Инициализация Flask
app = Flask(__name__)
CORS(app)

# Константы
API_TOKEN = "7970682497:AAGewCcSAzZ6BDIxROcqob3JV6_urFeJRls"
GROUP_CHAT_ID = -1002427889171
GROUP_ID = -1002427889171
WEBAPP_URL = "https://yourdomain.com/tg_bot"  # ЗАМЕНИТЕ НА ВАШ ДОМЕН
CREDENTIALS_FILE = 'service_account.json'

# Инициализация бота
bot = Bot(token=API_TOKEN)
dp = Dispatcher()
router = Router()
dp.include_router(router)

# Кэш событий
event_cache = {}
event_counter = 1

# Области доступа для Google Sheets API
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]

# HTML шаблон (встроенный для упрощения)
INDEX_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>neoved - Календарь мероприятий</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body>
    <div class="container">
        <!-- Шапка -->
        <div class="header">
            <div class="logo">neoved</div>
        </div>

        <!-- Основной контент -->
        <div class="content">
            <!-- Вкладка Календарь -->
            <div id="calendar-tab" class="tab-content active">
                <!-- Блок анонса -->
                <div class="announcement-section">
                    <div class="announcement-text">
                        Тут может быть ваш анонс<br>
                        Условия во вкладке «Реклама в боте»
                    </div>
                </div>

                <!-- Календарь -->
                <div class="calendar-section">
                    <div class="calendar-header">
                        <div class="month-year">
                            <span class="month">Сентябрь</span>
                            <span class="year">2025</span>
                        </div>
                    </div>

                    <div class="week-days">
                        <div>П</div><div>В</div><div>С</div><div>Ч</div><div>П</div><div>С</div><div>В</div>
                    </div>

                    <div class="calendar-grid">
                        <!-- Пустые дни -->
                        <div class="calendar-day empty"></div>
                        <!-- Дни месяца -->
                        <div class="calendar-day">2</div>
                        <div class="calendar-day">3</div>
                        <div class="calendar-day">4</div>
                        <div class="calendar-day">5</div>
                        <div class="calendar-day">6</div>
                        <div class="calendar-day">7</div>
                        <div class="calendar-day">8</div>
                        <div class="calendar-day">9</div>
                        <div class="calendar-day">10</div>
                        <div class="calendar-day">11</div>
                        <div class="calendar-day">12</div>
                        <div class="calendar-day">13</div>
                        <div class="calendar-day">14</div>
                        <div class="calendar-day">15</div>
                        <div class="calendar-day">16</div>
                        <div class="calendar-day">17</div>
                        <div class="calendar-day">18</div>
                        <div class="calendar-day">19</div>
                        <div class="calendar-day">20</div>
                        <div class="calendar-day">21</div>
                        <div class="calendar-day">22</div>
                        <div class="calendar-day">23</div>
                        <div class="calendar-day">24</div>
                        <div class="calendar-day has-events" data-day="25">25</div>
                        <div class="calendar-day">26</div>
                        <div class="calendar-day">27</div>
                        <div class="calendar-day">28</div>
                        <div class="calendar-day">29</div>
                        <div class="calendar-day">30</div>
                    </div>
                </div>

                <!-- События -->
                <div class="events-section">
                    <div class="event-date-header">Сп. 25.09</div>
                    <div class="event-item">
                        <div class="event-title">Конференция</div>
                        <div class="event-subtitle">Международная платежи</div>
                        <div class="event-details">
                            <div class="event-time">14:00 - 18:00</div>
                            <div class="event-location">Москва</div>
                        </div>
                        <div class="event-tags">
                            <span class="tag neoved">NEOVED</span>
                            <span class="tag online">Онлайн</span>
                        </div>
                        <div class="event-description">
                            Конференция по международным платежам, состоится 25 сентября в Москве, участники из 25 стран и более 20 специалистов, будут представлены доклады мастер-классы и дискуссии
                        </div>
                    </div>

                    <div class="event-item">
                        <div class="event-title">Библию Октября</div>
                        <div class="event-details">
                            <div class="event-time">Октябрь от 1.00 до 2.00</div>
                        </div>
                    </div>
                </div>

                <!-- Кнопки -->
                <div class="action-buttons">
                    <button class="btn-secondary" onclick="switchTab('add-event')">Предложить событие</button>
                    <button class="btn-primary" onclick="switchTab('advertising')">Реклама в боте</button>
                </div>
            </div>

            <!-- Вкладка Добавление события -->
            <div id="add-event-tab" class="tab-content">
                <!-- Блок анонса -->
                <div class="announcement-section">
                    <div class="announcement-text">
                        Тут может быть ваш анонс<br>
                        Условия во вкладке «Реклама в боте»
                    </div>
                </div>

                <div class="form-section">
                    <form id="event-form">
                        <div class="form-group">
                            <label class="form-label">Название события:</label>
                            <input type="text" class="form-input" name="event-name" placeholder="Введите название" required>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Дата:</label>
                            <input type="date" class="form-input" name="event-date" required>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Время:</label>
                            <input type="time" class="form-input" name="event-time" required>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Описание:</label>
                            <textarea class="form-textarea" name="event-description" placeholder="Опишите мероприятие" required></textarea>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Ссылка (если есть):</label>
                            <input type="url" class="form-input" name="event-link" placeholder="https://...">
                        </div>

                        <div class="form-group">
                            <label class="form-label">Город / онлайн:</label>
                            <input type="text" class="form-input" name="event-location" placeholder="Москва или онлайн" required>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Контактное лицо:</label>
                            <input type="text" class="form-input" name="event-contact" placeholder="Имя и контакты" required>
                        </div>

                        <div class="form-buttons">
                            <button type="button" class="btn-secondary" onclick="switchTab('calendar')">Назад</button>
                            <button type="submit" class="btn-primary">Отправить</button>
                        </div>
                    </form>
                </div>
            </div>

            <!-- Вкладка Реклама -->
            <div id="advertising-tab" class="tab-content">
                <!-- Блок анонса -->
                <div class="announcement-section">
                    <div class="announcement-text">
                        Тут может быть ваш анонс<br>
                        Условия во вкладке «Реклама в боте»
                    </div>
                </div>

                <div class="pricing-section">
                    <div class="pricing-header">
                        <div class="pricing-title">Платные пакеты размещения<br>баннера в ФРО календаре:</div>
                    </div>

                    <div class="tariffs">
                        <!-- Тариф Старт -->
                        <div class="tariff-card">
                            <div class="tariff-header">
                                <div class="tariff-name">Старт +</div>
                                <div class="tariff-price">10 000 ₽<span class="tariff-period">/ неделя</span></div>
                            </div>
                            <ul class="tariff-features">
                                <li>Ваш анонс в топе на главной</li>
                                <li>Видимость 100% при каждом запуске или атм</li>
                            </ul>
                        </div>

                        <!-- Тариф Бизнес -->
                        <div class="tariff-card">
                            <div class="tariff-header">
                                <div class="tariff-name">Бизнес +</div>
                                <div class="tariff-price">18 000 ₽<span class="tariff-period">/ 2 недели</span></div>
                            </div>
                            <ul class="tariff-features">
                                <li>Все на плече «Старт»</li>
                                <li>Отчет о просмотрах по загородным</li>
                            </ul>
                        </div>

                        <!-- Тариф Премиум -->
                        <div class="tariff-card">
                            <div class="tariff-header">
                                <div class="tariff-name">Премиум +</div>
                                <div class="tariff-price">32 000 ₽<span class="tariff-period">/ месяц</span></div>
                            </div>
                            <ul class="tariff-features">
                                <li>Все на плече «Бизнес»</li>
                                <li>Размещение рассылки по базе пользователей</li>
                                <li>Персональные предложения в главном чате</li>
                            </ul>
                        </div>
                    </div>

                    <div class="form-buttons">
                        <button type="button" class="btn-secondary" onclick="switchTab('calendar')">Назад</button>
                        <button type="button" class="btn-primary">Купить</button>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <div id="notification" class="notification">
        <div id="notification-message"></div>
    </div>

    <script src="/static/script.js"></script>
</body>
</html>"""


# Инициализация базы данных
def init_db():
    conn = sqlite3.connect("events.db")
    cursor = conn.cursor()

    # Таблица событий
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id          INTEGER   PRIMARY KEY AUTOINCREMENT,
            name        TEXT      NOT NULL,
            type        TEXT,
            date        TEXT      NOT NULL,
            time        TEXT      NOT NULL,
            description TEXT      NOT NULL,
            link        TEXT,
            location    TEXT      NOT NULL,
            contact     TEXT      NOT NULL,
            user_id     INTEGER,
            confirmed   INTEGER   DEFAULT 0,
            source      INTEGER   DEFAULT 0,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Таблица пользователей
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            username TEXT,
            first_name TEXT,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Таблица фото-анонсов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS photo_announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            link TEXT,
            photo_file_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            days INTEGER DEFAULT 30
        )
    """)

    conn.commit()
    conn.close()


# Функции очистки и проверки
def cleanup():
    """Очистка при завершении"""
    try:
        lock_file = "bot.lock"
        if os.path.exists(lock_file):
            os.remove(lock_file)
        logger.info("✅ Бот остановлен")
    except Exception as e:
        logger.error(f"Ошибка очистки: {e}")


def check_if_already_running():
    """Проверка, не запущен ли уже бот"""
    try:
        lock_file = "bot.lock"
        if os.path.exists(lock_file):
            # Проверим, жив ли процесс из lock файла
            with open(lock_file, 'r') as f:
                pid = f.read().strip()
            try:
                # Проверяем существует ли процесс
                os.kill(int(pid), 0)
                logger.error(f"❌ Бот уже запущен с PID {pid}!")
                return False
            except (ProcessLookupError, ValueError):
                # Процесс не существует, можно удалить старый lock
                os.remove(lock_file)
                logger.warning(f"Удален старый lock файл от PID {pid}")

        with open(lock_file, 'w') as f:
            f.write(str(os.getpid()))
        return True
    except Exception as e:
        logger.error(f"Ошибка проверки: {e}")
        return False


def signal_handler(sig, frame):
    """Обработчик сигналов завершения"""
    logger.info('🛑 Останавливаем бота...')
    cleanup()
    sys.exit(0)


# Функция для авторизации в Google Sheets
def authenticate_google_sheets():
    if not os.path.exists(CREDENTIALS_FILE):
        logger.warning("Файл service_account.json не найден, Google Sheets отключен")
        return None

    try:
        creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
        client = gspread.authorize(creds)
        sheet = client.open_by_url(
            "https://docs.google.com/spreadsheets/d/1ZB7s_ZYFWJJSx_UR2mIEkW8qqh07FLyosrqytUPU4xc/edit").sheet1
        return sheet
    except Exception as e:
        logger.error(f"Ошибка подключения к Google Sheets: {e}")
        return None


# Маршруты Flask
@app.route('/')
def index():
    return 'Welcome to neoved calendar!'


@app.route('/tg_bot')
def tg_bot():
    """Главная страница мини-приложения"""
    return render_template_string(INDEX_HTML)


@app.route('/static/<path:filename>')
def serve_static(filename):
    """Отдача статических файлов"""
    # В продакшене файлы должны быть в папке static
    # Здесь возвращаем встроенные стили/скрипты
    if filename == 'style.css':
        return app.response_class(
            response=open('style.css').read() if os.path.exists('style.css') else '',
            mimetype='text/css'
        )
    elif filename == 'script.js':
        return app.response_class(
            response=open('script.js').read() if os.path.exists('script.js') else '',
            mimetype='application/javascript'
        )
    else:
        abort(404)


@app.route("/api/photo-announcements")
def photo_announcements():
    conn = sqlite3.connect("events.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, link, photo_file_id, created_at, days
        FROM photo_announcements
        WHERE datetime(created_at, '+' || days || ' days') > datetime('now')
        ORDER BY id DESC
        LIMIT 20
    """)
    rows = cursor.fetchall()
    conn.close()

    result = []
    for row in rows:
        aid, link, photo_file_id, created_at, days = row
        img_url = f"https://uniformly-current-chimp.cloudpub.ru:443/api/photo?file_id={photo_file_id}"
        result.append({
            "id": aid,
            "link": link,
            "img_url": img_url
        })

    return jsonify(result)


@app.route("/api/photo")
def get_photo():
    file_id = request.args.get("file_id")
    if not file_id:
        abort(400)

    try:
        url_get_file = f"https://api.telegram.org/bot{API_TOKEN}/getFile?file_id={file_id}"
        file_info = requests.get(url_get_file, timeout=10).json()
        if not file_info.get("ok"):
            abort(404)

        file_path = file_info["result"]["file_path"]
        url_file = f"https://api.telegram.org/file/bot{API_TOKEN}/{file_path}"
        file_data = requests.get(url_file, timeout=10).content

        return send_file(BytesIO(file_data), mimetype="image/jpeg")
    except Exception as e:
        logger.error(f"Ошибка загрузки фото: {e}")
        abort(500)


@app.route('/api/events-by-date')
def events_by_date():
    date = request.args.get('date')
    if not date:
        return jsonify([])

    conn = sqlite3.connect("events.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, type, name, time, location, source
        FROM events
        WHERE date = ? AND confirmed = 1
        ORDER BY time
    """, (date,))
    rows = cursor.fetchall()

    events = [
        {
            "id": row[0],
            "type": row[1] or "",
            "name": row[2],
            "time": row[3],
            "location": row[4],
            "source": row[5]
        }
        for row in rows
    ]

    cursor.close()
    conn.close()
    return jsonify(events)


@app.route('/api/event-details')
def event_details():
    event_id = request.args.get('id')
    if not event_id:
        return jsonify({"error": "Missing event ID"}), 400

    conn = sqlite3.connect("events.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name, date, time, description, location, contact, link, user_id
        FROM events WHERE id = ? AND confirmed = 1
    """, (event_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if not row:
        return jsonify({"error": "Event not found"}), 404

    return jsonify({
        "name": row[0],
        "date": row[1],
        "time": row[2],
        "description": row[3],
        "location": row[4],
        "contact": row[5],
        "link": row[6],
        "user_id": row[7]
    })


@app.route('/api/events')
def get_events_by_month():
    try:
        year = int(request.args.get('year', datetime.now().year))
        month = int(request.args.get('month', datetime.now().month))
    except (TypeError, ValueError):
        return jsonify({"error": "Некорректные параметры"}), 400

    start_date = f"{year}-{month:02d}-01"
    end_day = monthrange(year, month)[1]
    end_date = f"{year}-{month:02d}-{end_day:02d}"

    conn = sqlite3.connect("events.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT date FROM events 
        WHERE date BETWEEN ? AND ? AND confirmed = 1
    """, (start_date, end_date))

    rows = cursor.fetchall()
    conn.close()

    days = sorted({int(row[0].split("-")[2]) for row in rows})
    return jsonify({"days": days})


@app.route('/submit-event', methods=['POST'])
def submit_event():
    global event_counter

    data = request.json
    if not data:
        return jsonify({"error": "No data provided"}), 400

    required_fields = ['event-name', 'event-date', 'event-time', 'event-description',
                       'event-location', 'event-contact']

    missing_fields = [field for field in required_fields if not data.get(field)]
    if missing_fields:
        return jsonify({"error": f"Missing required fields: {', '.join(missing_fields)}"}), 400

    event_id = event_counter
    event_counter += 1
    event_cache[event_id] = data

    # Формируем текст для модерации
    text = (
        f"📅 Новое событие на модерацию:\n\n"
        f"📍 Название: {data['event-name']}\n"
        f"📅 Дата: {data['event-date']}\n"
        f"⏰ Время: {data['event-time']}\n"
        f"📝 Описание: {data['event-description']}\n"
        f"🔗 Ссылка: {data.get('event-link', '—')}\n"
        f"🌍 Место: {data['event-location']}\n"
        f"👤 Контакт: {data['event-contact']}\n"
        f"🆔 User ID: {data.get('user_id', 'Неизвестен')}"
    )

    async def send():
        try:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Одобрить", callback_data=f"YES:{event_id}"),
                    InlineKeyboardButton(text="❌ Отклонить", callback_data=f"NO:{event_id}")
                ]
            ])
            await bot.send_message(GROUP_CHAT_ID, text, reply_markup=keyboard)
            logger.info(f"Событие {event_id} отправлено на модерацию")
        except Exception as e:
            logger.error(f"Ошибка отправки на модерацию: {e}")

    # Запускаем отправку в фоне
    asyncio.run_coroutine_threadsafe(send(), asyncio.get_event_loop())
    return jsonify({"message": "Событие отправлено на модерацию"}), 200


# Функции уведомлений
async def notify_user_event_approved(user_id: int, event_name: str, event_date: str):
    """Отправляет уведомление пользователю об одобрении события"""
    try:
        message_text = (
            f"🎉 Отличные новости!\n\n"
            f"Ваше мероприятие «{event_name}» одобрено и добавлено в календарь!\n"
            f"📅 Дата: {event_date}\n\n"
            f"Теперь все пользователи смогут увидеть ваше событие в календаре.\n"
            f"Спасибо за участие в развитии нашего сообщества! 🚀"
        )

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📅 Открыть календарь", web_app=types.WebAppInfo(url=WEBAPP_URL))]
        ])

        await bot.send_message(user_id, message_text, reply_markup=keyboard)
        logger.info(f"Уведомление об одобрении отправлено пользователю {user_id}")
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления пользователю {user_id}: {e}")


async def notify_user_event_rejected(user_id: int, event_name: str):
    """Отправляет уведомление пользователю об отклонении события"""
    try:
        message_text = (
            f"❌ К сожалению, ваше мероприятие «{event_name}» не было добавлено в календарь.\n\n"
            f"Возможные причины:\n"
            f"• Недостаточно информации о мероприятии\n"
            f"• Не соответствует тематике календаря\n"
            f"• Дублирование существующего события\n"
            f"• Нарушение правил размещения\n\n"
            f"Вы можете подать заявку снова с более подробной информацией или обратиться к администраторам за разъяснениями."
        )

        await bot.send_message(user_id, message_text)
        logger.info(f"Уведомление об отклонении отправлено пользователю {user_id}")
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления об отклонении пользователю {user_id}: {e}")


# Обработчики Telegram
@router.message(F.text == "/start")
async def start_handler(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name

    # Добавляем пользователя в БД
    await add_user_to_db(user_id, username, first_name)

    if await is_user_subscribed(user_id):
        # Пользователь подписан — показываем Web App
        await message.answer(
            "✅ Добро пожаловать в календарь мероприятий neoved!\n\n"
            "Здесь вы можете:\n"
            "📅 Просматривать актуальные события\n"
            "➕ Предлагать свои мероприятия\n"
            "📢 Размещать рекламу\n\n"
            "Откройте мини-приложение для начала работы:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📱 Открыть календарь", web_app=types.WebAppInfo(url=WEBAPP_URL))]
            ])
        )
    else:
        # Пользователь не подписан
        await message.answer(
            "👋 Добро пожаловать в календарь мероприятий neoved!\n\n"
            "⚠️ Чтобы пользоваться календарем, нужно подписаться на наш канал:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📢 Перейти в канал", url="https://t.me/neoved_io")],
                [InlineKeyboardButton(text="✅ Я подписался", callback_data="check_subscription")]
            ])
        )


@router.callback_query(F.data == "check_subscription")
async def check_subscription(callback: CallbackQuery):
    user_id = callback.from_user.id
    if await is_user_subscribed(user_id):
        await callback.message.edit_text(
            "🎉 Отлично! Подписка подтверждена!\n\n"
            "Теперь вы можете пользоваться всеми функциями календаря:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📅 Открыть календарь", web_app=types.WebAppInfo(url=WEBAPP_URL))],
                [InlineKeyboardButton(text="➕ Добавить событие", web_app=types.WebAppInfo(url=WEBAPP_URL))]
            ])
        )
        await callback.answer()
    else:
        await callback.answer("❌ Вы еще не подписались на канал", show_alert=True)


# Обработчик модерации событий
@router.callback_query(F.data.startswith("YES:") | F.data.startswith("NO:"))
async def handle_moderation(callback: CallbackQuery):
    try:
        action, event_id_str = callback.data.split(":", 1)
        event_id = int(event_id_str)

        if event_id not in event_cache:
            await callback.answer("❌ Событие не найдено или уже обработано", show_alert=True)
            return

        event_data = event_cache[event_id]
        user_id = event_data.get('user_id')
        event_name = event_data.get('event-name', 'Неизвестное событие')
        event_date = event_data.get('event-date', '')

        if action == "YES":
            # Добавляем событие в базу данных
            conn = sqlite3.connect("events.db")
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO events (name, type, date, time, description, link, location, contact, user_id, confirmed, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """, (
                event_data['event-name'],
                event_data.get('event-type', ''),
                event_data['event-date'],
                event_data['event-time'],
                event_data['event-description'],
                event_data.get('event-link', ''),
                event_data['event-location'],
                event_data['event-contact'],
                user_id,
                1 if event_data.get('event-source') == '1' else 0
            ))
            conn.commit()
            conn.close()

            # Отправляем уведомление пользователю
            if user_id and str(user_id).isdigit():
                asyncio.create_task(notify_user_event_approved(int(user_id), event_name, event_date))

            await callback.message.edit_text(f"✅ Событие «{event_name}» добавлено в календарь!\n\n"
                                             f"Пользователь получил уведомление об одобрении.")
            await callback.answer("Событие одобрено!")

        else:  # NO
            # Отправляем уведомление об отклонении
            if user_id and str(user_id).isdigit():
                asyncio.create_task(notify_user_event_rejected(int(user_id), event_name))

            await callback.message.edit_text(f"❌ Событие «{event_name}» отклонено!\n\n"
                                             f"Пользователь получил уведомление об отклонении.")
            await callback.answer("Событие отклонено!")

        # Удаляем событие из кэша
        del event_cache[event_id]

    except Exception as e:
        logger.error(f"Ошибка обработки модерации: {e}")
        await callback.answer("❌ Произошла ошибка", show_alert=True)


# Дополнительные функции
async def add_user_to_db(user_id: int, username: str = None, first_name: str = None):
    """Добавляет пользователя в базу данных"""
    try:
        conn = sqlite3.connect("events.db")
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO users (user_id, username, first_name) 
            VALUES (?, ?, ?)
        """, (user_id, username, first_name))
        conn.commit()
        conn.close()
        logger.info(f"Пользователь {user_id} добавлен в БД")
    except Exception as e:
        logger.error(f"Ошибка добавления пользователя в БД: {e}")


async def is_user_subscribed(user_id: int) -> bool:
    """Проверяет подписку пользователя на канал"""
    try:
        member = await bot.get_chat_member(chat_id="@neoved_io", user_id=user_id)
        return member.status in ["member", "creator", "administrator"]
    except Exception as e:
        logger.error(f"Ошибка проверки подписки: {e}")
        # В случае ошибки считаем, что пользователь подписан (для тестирования)
        return True


# Запуск серверов
def run_flask():
    logger.info("🌐 Запуск Flask сервера на порту 5000")
    app.run(host='0.0.0.0', port=5000, debug=False)


async def start_bot():
    logger.info("🤖 Запуск Telegram бота")
    await dp.start_polling(bot)


if __name__ == "__main__":
    # Инициализация базы данных
    init_db()

    # Регистрируем обработчики
    atexit.register(cleanup)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Проверяем, не запущен ли уже бот
    if not check_if_already_running():
        logger.error("❌ Не удалось запустить бота - уже запущен другой экземпляр")
        sys.exit(1)

    try:
        # Создаем новый event loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        # Запускаем Flask в отдельном потоке
        logger.info("🚀 Запускаем Flask в отдельном потоке")
        flask_thread = threading.Thread(target=run_flask, daemon=True)
        flask_thread.start()

        # Даем Flask время запуститься
        import time

        time.sleep(2)

        # Запускаем Telegram бота
        logger.info("🚀 Запускаем Telegram бота")
        loop.run_until_complete(start_bot())

    except KeyboardInterrupt:
        logger.info("🛑 Остановлено пользователем")
    except Exception as e:
        logger.error(f"❌ Ошибка запуска: {e}")
    finally:
        cleanup()