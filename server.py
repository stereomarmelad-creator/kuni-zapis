#!/usr/bin/env python3
"""Сервер записи на услуги с Telegram-уведомлениями"""

import json
import os
import urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

DATA_FILE = '/root/kuni/bookings.json'
PORT = 9093
TELEGRAM_TOKEN = '8900404748:***'
ADMIN_CHAT_ID = '1126501174'

def load_bookings():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def save_booking(booking):
    bookings = load_bookings()
    booking['id'] = len(bookings) + 1
    booking['date'] = datetime.now().isoformat()
    bookings.append(booking)
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(bookings, f, ensure_ascii=False, indent=2)
    return booking

def send_telegram_message(chat_id, text):
    """Отправляем сообщение через Telegram Bot API"""
    if not TELEGRAM_TOKEN:
        return False
    
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    
    # Экранируем Markdown
    text = text.replace('*', '').replace('_', '').replace('[', '').replace(']', '')
    
    data = json.dumps({
        'chat_id': chat_id,
        'text': text,
        'parse_mode': 'HTML'
    }).encode('utf-8')
    
    try:
        req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
        response = urllib.request.urlopen(req, timeout=10)
        result = json.loads(response.read())
        return result.get('ok', False)
    except Exception as e:
        print(f"❌ Ошибка отправки: {e}")
        return False

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path == '/api/book':
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length)
            
            try:
                booking = json.loads(body)
                
                # Нежность не требует services
                if not booking.get('services') and not booking.get('tenderness'):
                    self.send_json(400, {'error': 'No services selected'})
                    return
                
                # Если нежность, добавляем её в services для сообщения
                if booking.get('tenderness'):
                    selected = booking.get('selectedTenderness', [])
                    if selected:
                        booking['services'] = selected + booking.get('services', [])
                    else:
                        booking['services'] = ['🌸 Нежность'] + booking.get('services', [])
                
                saved = save_booking(booking)
                
                services_str = '、'.join(booking.get('services', []))
                location = booking.get('location', 'не указано')
                time = booking.get('time', 'не указано')
                duration = booking.get('duration', 'не указано')
                mood = booking.get('mood', '—')
                comment = booking.get('comment', '') or '—'
                date = booking.get('dateLabel', booking.get('date', 'не указано'))
                
                message = f"""💋 <b>Новая запись!</b>

📅 <b>Дата:</b> {date}
📋 <b>Услуги:</b> {services_str}
🎭 <b>Настроение:</b> {mood}
📍 <b>Место:</b> {location}
🕐 <b>Время:</b> {time} ({duration})
💬 <b>Комментарий:</b> {comment}

<i>Она выбрала... 😏</i>"""
                
                notify = send_telegram_message(ADMIN_CHAT_ID, message)
                
                self.send_json(200, {
                    'ok': True,
                    'id': saved['id'],
                    'notify_sent': notify
                })
                
            except Exception as e:
                self.send_json(500, {'error': str(e)})
        
        elif self.path.startswith('/api/delete/'):
            try:
                booking_id = int(self.path.split('/')[-1])
                bookings = load_bookings()
                bookings = [b for b in bookings if b.get('id') != booking_id]
                with open(DATA_FILE, 'w', encoding='utf-8') as f:
                    json.dump(bookings, f, ensure_ascii=False, indent=2)
                self.send_json(200, {'ok': True})
            except Exception as e:
                self.send_json(500, {'error': str(e)})
        
        else:
            self.send_json(404, {'error': 'Not found'})
    
    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self.send_html_file('/root/kuni/index.html')
        elif self.path == '/landing.html':
            self.send_html_file('/root/kuni/landing.html')
        elif self.path == '/api/bookings':
            bookings = load_bookings()
            self.send_json(200, bookings)
        else:
            self.send_json(404, {'error': 'Not found'})
    
    def send_json(self, code, data):
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode())
    
    def send_html_file(self, filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(content.encode('utf-8'))
        except FileNotFoundError:
            self.send_json(404, {'error': 'File not found'})
    
    def log_message(self, format, *args):
        pass

if __name__ == '__main__':
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'w') as f:
            json.dump([], f)
    
    server = HTTPServer(('0.0.0.0', PORT), Handler)
    print(f"✅ Сервер запущен: http://0.0.0.0:{PORT}")
    print(f"📊 Записи: {DATA_FILE}")
    print(f"💋 Telegram: {'✅' if TELEGRAM_TOKEN else '❌'}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑 Остановлен")
        server.server_close()
