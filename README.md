# portpilot

> Узнай, кто занял порт, и освободи его за пару секунд. Удобное меню, без зависимостей.

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/зависимости-нет-brightgreen?style=flat-square)
![Platform](https://img.shields.io/badge/платформа-Windows%20%7C%20macOS%20%7C%20Linux-333?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)

**PortPilot** — маленькая утилита для разработчиков и не только.  
Когда видишь ошибку вроде Port 3000 is already in use, просто открываешь PortPilot, находишь процесс и освобождаешь порт.

## Возможности

- ✅ **Меню без команд** — запустил и выбрал нужный пункт
- ✅ **Поиск по порту** — сразу видно, какой процесс занял порт
- ✅ **Список портов** — можно посмотреть активные LISTEN-порты
- ✅ **Завершение процесса** — с подтверждением (без случайных убийств)
- ✅ **Без зависимостей** — чистый Python
- ✅ **Windows / macOS / Linux**

## Быстрый старт (Windows, без команд)

1. Скачайте проект: **Code → Download ZIP** и распакуйте
2. Дважды кликните **Start-PortPilot.bat**
3. Выберите нужный пункт меню

> Нужен установленный Python 3.9+.

## Запуск через меню (любой ОС)

`ash
python portpilot.py
`

Появится меню:

`	ext
  PortPilot — кто занял порт?
  ===========================

  [1] Показать занятые порты
  [2] Найти процесс по порту
  [3] Освободить порт (завершить процесс)
  [0] Выход
`

## Быстрый запуск командой (по желанию)

`ash
# узнать, кто занял порт 3000
python portpilot.py 3000

# показать список портов
python portpilot.py --list

# найти и завершить процесс на порту 3000 (будет подтверждение)
python portpilot.py 3000 --kill
`

## Примеры

`ash
python portpilot.py 5173
python portpilot.py --port 8080
python portpilot.py --port 8080 --kill
`

## Как это работает

- **Windows:** использует 
etstat + 	asklist / 	askkill
- **Linux/macOS:** использует lsof (если установлен) или ss

Утилита не требует админ-прав для просмотра портов, но для завершения системных процессов права могут понадобиться.

## Безопасность

- Перед завершением процесса PortPilot показывает PID и имя процесса и спрашивает подтверждение.
- Не завершайте системные процессы, если не уверены, что они делают.

## Лицензия

[MIT](LICENSE)
