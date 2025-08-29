document.addEventListener('DOMContentLoaded', function() {
    initApp();
});

function initApp() {
    initCalendar();
    initForm();
    setupEventHandlers();

    // Устанавливаем текущую дату в форме
    const today = new Date();
    const dateInput = document.querySelector('input[name="event-date"]');
    const timeInput = document.querySelector('input[name="event-time"]');

    if (dateInput) {
        dateInput.value = today.toISOString().split('T')[0];
    }
    if (timeInput) {
        timeInput.value = '12:00';
    }
}

function switchTab(tabName) {
    // Скрываем все вкладки
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));

    // Показываем нужную вкладку
    document.getElementById(`${tabName}-tab`).classList.add('active');
}

function initCalendar() {
    // Инициализация календаря
    const calendarDays = document.querySelectorAll('.calendar-day:not(.empty)');
    calendarDays.forEach(day => {
        day.addEventListener('click', function() {
            // Убираем выделение у всех дней
            calendarDays.forEach(d => d.classList.remove('selected'));
            // Добавляем выделение текущему дню
            this.classList.add('selected');

            // Показываем уведомление
            const dayNumber = this.textContent;
            if (dayNumber && !isNaN(dayNumber)) {
                showNotification(`Выбрана дата: ${dayNumber} сентября`, 'success');

                // Загружаем события для выбранной даты
                loadEventsForDate(2025, 9, parseInt(dayNumber));
            }
        });
    });
}

function initForm() {
    const form = document.getElementById('event-form');
    if (form) {
        form.addEventListener('submit', function(e) {
            e.preventDefault();

            const formData = new FormData(form);
            const data = Object.fromEntries(formData.entries());

            // Добавляем user_id из Telegram Web App
            if (window.Telegram && Telegram.WebApp && Telegram.WebApp.initDataUnsafe) {
                data.user_id = Telegram.WebApp.initDataUnsafe.user?.id || Math.floor(Math.random() * 1000000);
            } else {
                data.user_id = Math.floor(Math.random() * 1000000);
            }

            // Преобразуем данные для отправки на сервер
            const eventData = {
                'event-name': data['event-name'],
                'event-date': data['event-date'],
                'event-time': data['event-time'],
                'event-description': data['event-description'],
                'event-link': data['event-link'] || '',
                'event-location': data['event-location'],
                'event-contact': data['event-contact'],
                'user_id': data.user_id
            };

            // Отправляем данные на сервер
            fetch('/submit-event', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(eventData)
            })
            .then(response => response.json())
            .then(result => {
                if (result.error) {
                    showNotification(`Ошибка: ${result.error}`, 'error');
                } else {
                    showNotification('Событие отправлено на модерацию!', 'success');
                    form.reset();
                    // Возвращаемся на главную через 2 секунды
                    setTimeout(() => {
                        switchTab('calendar');
                    }, 2000);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                showNotification('Произошла ошибка при отправке', 'error');
            });
        });
    }
}

function setupEventHandlers() {
    // Обработчик для кнопки покупки рекламы
    document.addEventListener('click', function(e) {
        if (e.target.textContent === 'Купить') {
            showNotification('Функция покупки будет доступна позже', 'success');
        }
    });
}

function showNotification(message, type = 'success') {
    const notification = document.getElementById('notification');
    const messageEl = document.getElementById('notification-message');

    if (!notification || !messageEl) return;

    messageEl.textContent = message;
    notification.className = `notification ${type}`;

    // Показываем уведомление
    setTimeout(() => {
        notification.classList.add('show');
    }, 100);

    // Скрываем через 5 секунд
    setTimeout(() => {
        notification.classList.remove('show');
    }, 5000);
}

// Функции для работы с API
function loadCalendar(year, month) {
    fetch(`/api/events?year=${year}&month=${month}`)
        .then(response => response.json())
        .then(data => {
            if (data.days) {
                updateCalendarWithEvents(data.days);
            }
        })
        .catch(error => {
            console.error('Ошибка загрузки календаря:', error);
        });
}

function loadEventsForDate(year, month, day) {
    const date = `${year}-${month.toString().padStart(2, '0')}-${day.toString().padStart(2, '0')}`;

    fetch(`/api/events-by-date?date=${date}`)
        .then(response => response.json())
        .then(events => {
            updateEventsDisplay(events, day);
        })
        .catch(error => {
            console.error('Ошибка загрузки событий:', error);
        });
}

function updateCalendarWithEvents(eventDays) {
    // Убираем все метки событий
    document.querySelectorAll('.calendar-day').forEach(day => {
        day.classList.remove('has-events');
    });

    // Добавляем метки для дней с событиями
    eventDays.forEach(dayNumber => {
        const dayElement = document.querySelector(`.calendar-day[data-day="${dayNumber}"]`);
        if (dayElement) {
            dayElement.classList.add('has-events');
        }
    });
}

function updateEventsDisplay(events, day) {
    const eventsSection = document.querySelector('.events-section');
    if (!eventsSection) return;

    let eventsHTML = `<div class="event-date-header">Сп. ${day}.09</div>`;

    if (events.length === 0) {
        eventsHTML += '<div class="no-events">На эту дату событий нет</div>';
    } else {
        events.forEach(event => {
            eventsHTML += `
                <div class="event-item" data-event-id="${event.id}">
                    <div class="event-title">${event.name}</div>
                    <div class="event-details">
                        <div class="event-time">${event.time}</div>
                        <div class="event-location">${event.location}</div>
                    </div>
                    <div class="event-tags">
                        ${event.source === 1 ? '<span class="tag neoved">NEOVED</span>' : ''}
                        ${event.location && event.location.toLowerCase().includes('онлайн') ? '<span class="tag online">Онлайн</span>' : ''}
                    </div>
                </div>
            `;
        });
    }

    eventsSection.innerHTML = eventsHTML;
}

function showEventDetails(eventId) {
    fetch(`/api/event-details?id=${eventId}`)
        .then(response => response.json())
        .then(event => {
            if (event.error) {
                showNotification('Событие не найдено', 'error');
                return;
            }

            // Показываем детали события (можно реализовать модальное окно)
            showNotification(`Подробности: ${event.name}`, 'success');
        })
        .catch(error => {
            console.error('Ошибка загрузки деталей события:', error);
            showNotification('Ошибка загрузки деталей', 'error');
        });
}

// Инициализация при загрузке
window.addEventListener('load', function() {
    // Загружаем календарь для текущего месяца
    loadCalendar(2025, 9);

    // Загружаем фото-анонсы
    loadPhotoAnnouncements();
});

// Загрузка фото-анонсов
function loadPhotoAnnouncements() {
    fetch('/api/photo-announcements')
        .then(response => response.json())
        .then(announcements => {
            // Можно добавить отображение фото-анонсов в интерфейс
            console.log('Загружены фото-анонсы:', announcements);
        })
        .catch(error => {
            console.error('Ошибка загрузки фото-анонсов:', error);
        });
}

// Telegram Web App интеграция
if (window.Telegram && Telegram.WebApp) {
    // Настраиваем Telegram Web App
    Telegram.WebApp.ready();
    Telegram.WebApp.expand();

    // Настраиваем главную кнопку
    Telegram.WebApp.MainButton.setText('Закрыть');
    Telegram.WebApp.MainButton.onClick(() => {
        Telegram.WebApp.close();
    });

    // Обработка данных от Telegram
    const initData = Telegram.WebApp.initDataUnsafe;
    if (initData && initData.user) {
        console.log('Пользователь Telegram:', initData.user);
    }
}