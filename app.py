from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import os
import sys
import threading
import time
import json
import sqlite3
import requests
from bs4 import BeautifulSoup
import speech_recognition as sr
import pyttsx3
from pvporcupine import create
from pvrecorder import PvRecorder
import subprocess
import google.generativeai as genai
from config import GEMINI_API_KEY
import socket

# Flask app setup
app = Flask(__name__)
CORS(app, origins="*")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

# Configuration
WAKE_WORD = "hey ruther"
if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
    print("Please set your Gemini API key in config.py")
    print("Get your key from: https://makersuite.google.com/app/apikey")
    sys.exit(1)

# Configure Gemini
genai.configure(api_key=GEMINI_API_KEY)

class ChatStorage:
    def __init__(self, db_path="ruther_chat.db"):
        self.db_path = db_path
        self.init_db()

    def init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    user_message TEXT,
                    ai_response TEXT,
                    date DATE DEFAULT CURRENT_DATE
                )
            """)

    def save_chat(self, user_msg, ai_response):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("INSERT INTO chats (user_message, ai_response) VALUES (?, ?)",
                        (user_msg, ai_response))

    def get_chat_history(self, limit=50):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT user_message, ai_response, timestamp FROM chats ORDER BY id DESC LIMIT ?",
                                (limit,))
            return cursor.fetchall()[::-1]

    def get_chats_by_date_range(self, start_date=None, end_date=None):
        with sqlite3.connect(self.db_path) as conn:
            if start_date and end_date:
                cursor = conn.execute("""
                    SELECT user_message, ai_response, timestamp, date
                    FROM chats
                    WHERE date BETWEEN ? AND ?
                    ORDER BY timestamp ASC
                """, (start_date, end_date))
            elif start_date:
                cursor = conn.execute("""
                    SELECT user_message, ai_response, timestamp, date
                    FROM chats
                    WHERE date >= ?
                    ORDER BY timestamp ASC
                """, (start_date,))
            elif end_date:
                cursor = conn.execute("""
                    SELECT user_message, ai_response, timestamp, date
                    FROM chats
                    WHERE date <= ?
                    ORDER BY timestamp ASC
                """, (end_date,))
            else:
                cursor = conn.execute("""
                    SELECT user_message, ai_response, timestamp, date
                    FROM chats
                    ORDER BY timestamp ASC
                """)
            return cursor.fetchall()

    def get_dates_with_chats(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT DISTINCT date, COUNT(*) as chat_count
                FROM chats
                GROUP BY date
                ORDER BY date DESC
            """)
            return cursor.fetchall()

class VoiceInterface:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.engine = None
        self.is_listening = False

    def speak(self, text):
        if not self.engine:
            self.engine = pyttsx3.init()
        self.engine.say(text)
        self.engine.runAndWait()

    def listen(self):
        with sr.Microphone() as source:
            print("Listening...")
            try:
                audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=10)
                text = self.recognizer.recognize_google(audio)
                return text.lower()
            except sr.WaitTimeoutError:
                return None
            except sr.UnknownValueError:
                return None
            except Exception as e:
                print(f"Error in speech recognition: {e}")
                return None

class EnvironmentalControls:
    @staticmethod
    def shutdown():
        if os.name == 'nt':  # Windows
            subprocess.call("shutdown /s /t 0", shell=True)
        else:
            subprocess.call("sudo shutdown now", shell=True)
        return True

    @staticmethod
    def reboot():
        if os.name == 'nt':  # Windows
            subprocess.call("shutdown /r /t 0", shell=True)
        else:
            subprocess.call("sudo reboot", shell=True)
        return True

    @staticmethod
    def sleep():
        if os.name == 'nt':  # Windows
            subprocess.call("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
        else:
            subprocess.call("systemctl suspend", shell=True)
        return True

class DataFetcher:
    @staticmethod
    def search_google(query, num_results=5):
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            url = f"https://www.google.com/search?q={query}&num={num_results}"
            response = requests.get(url, headers=headers)
            soup = BeautifulSoup(response.text, 'html.parser')

            results = []
            for result in soup.find_all('div', class_='tF2Cxc')[:num_results]:
                title = result.find('h3').text if result.find('h3') else "No title"
                link = result.find('a')['href'] if result.find('a') else ""
                snippet = result.find('span', class_='aCOpRe').text if result.find('span', class_='aCOpRe') else ""
                results.append({"title": title, "link": link, "snippet": snippet})

            return results
        except Exception as e:
            return f"Error fetching Google results: {e}"

    @staticmethod
    def search_brave(query, num_results=5):
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            url = f"https://search.brave.com/search?q={query}&num={num_results}"
            response = requests.get(url, headers=headers)
            soup = BeautifulSoup(response.text, 'html.parser')

            results = []
            for result in soup.find_all('div', class_='snippet')[:num_results]:
                title = result.find('a').text if result.find('a') else "No title"
                link = result.find('a')['href'] if result.find('a') else ""
                snippet = result.find('p').text if result.find('p') else ""
                results.append({"title": title, "link": link, "snippet": snippet})

            return results
        except Exception as e:
            return f"Error fetching Brave results: {e}"

class RutherAI:
    def __init__(self):
        try:
            # Try the latest working model
            self.model = genai.GenerativeModel('models/gemini-2.5-flash')
        except Exception as e:
            try:
                # Fallback to 2.0 flash
                self.model = genai.GenerativeModel('models/gemini-2.0-flash')
            except Exception as e2:
                try:
                    # Another fallback
                    self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
                except Exception as e3:
                    print(f"Error configuring Gemini model: {e3}")
                    # Last resort
                    self.model = genai.GenerativeModel('gemini-flash-latest')
        self.chat_storage = ChatStorage()
        self.voice = VoiceInterface()
        self.env_controls = EnvironmentalControls()
        self.data_fetcher = DataFetcher()
        self.is_awake = False

    def process_command(self, command):
        command_lower = command.lower()

        # Handle environmental controls
        if "shutdown" in command_lower or "shut down" in command_lower:
            success = self.env_controls.shutdown()
            if success:
                socketio.emit('system_command', {'command': 'shutdown'})
            return "Shutting down the system..."
        elif "reboot" in command_lower or "restart" in command_lower:
            success = self.env_controls.reboot()
            if success:
                socketio.emit('system_command', {'command': 'reboot'})
            return "Rebooting the system..."
        elif "sleep" in command_lower:
            success = self.env_controls.sleep()
            if success:
                socketio.emit('system_command', {'command': 'sleep'})
            return "Putting the system to sleep..."

        # Handle search commands
        elif command_lower.startswith("search google"):
            query = command[13:].strip()
            results = self.data_fetcher.search_google(query)
            if isinstance(results, list):
                response = "Google Search Results:\n"
                for i, result in enumerate(results, 1):
                    response += f"{i}. {result['title']}\n   {result['link']}\n   {result['snippet']}\n\n"
                return response
            else:
                return results
        elif command_lower.startswith("search brave"):
            query = command[12:].strip()
            results = self.data_fetcher.search_brave(query)
            if isinstance(results, list):
                response = "Brave Search Results:\n"
                for i, result in enumerate(results, 1):
                    response += f"{i}. {result['title']}\n   {result['link']}\n   {result['snippet']}\n\n"
                return response
            else:
                return results

        # Default to Gemini chat
        else:
            response = self.chat_with_gemini(command)
            return response

    def chat_with_gemini(self, user_input):
        try:
            # Add system context for personalized responses
            system_context = """You are Ruther AI, an intelligent JARVIS-like AI assistant created for the user.
            Your name is Ruther AI. You are helpful, witty, and conversational.
            You can control computer systems, search the web, and chat naturally.
            Always be helpful and engaging. Never say you don't have a name."""

            prompt = f"{system_context}\n\nUser: {user_input}\n\nRuther AI:"
            response = self.model.generate_content(prompt)
            response_text = response.text
            self.chat_storage.save_chat(user_input, response_text)

            # Emit to web clients
            socketio.emit('new_message', {
                'user_message': user_input,
                'ai_response': response_text,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
            })

            return response_text
        except Exception as e:
            error_msg = f"Error communicating with Gemini: {e}"
            socketio.emit('error', {'message': error_msg})
            return error_msg

# Global AI instance
ruther_ai = RutherAI()

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/chat-history')
def get_chat_history():
    try:
        history = ruther_ai.chat_storage.get_chat_history()
        return jsonify({
            'success': True,
            'chats': [{
                'user_message': chat[0],
                'ai_response': chat[1],
                'timestamp': chat[2]
            } for chat in history]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/chat-dates')
def get_chat_dates():
    try:
        dates = ruther_ai.chat_storage.get_dates_with_chats()
        return jsonify({
            'success': True,
            'dates': [{
                'date': date[0],
                'count': date[1]
            } for date in dates]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/chat-by-date')
def get_chat_by_date():
    start_date = request.args.get('start')
    end_date = request.args.get('end')

    try:
        chats = ruther_ai.chat_storage.get_chats_by_date_range(start_date, end_date)
        return jsonify({
            'success': True,
            'chats': [{
                'user_message': chat[0],
                'ai_response': chat[1],
                'timestamp': chat[2],
                'date': chat[3]
            } for chat in chats]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@socketio.on('send_message')
def handle_message(data):
    user_message = data.get('message', '')
    if user_message:
        response = ruther_ai.process_command(user_message)
        socketio.emit('message_response', {
            'user_message': user_message,
            'ai_response': response,
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
        })

# Global voice thread control
voice_thread = None
voice_active = False

@socketio.on('start_voice')
def handle_start_voice():
    global voice_thread, voice_active
    if voice_active:
        return

    voice_active = True
    socketio.emit('voice_status', {'status': 'listening'})

    def continuous_voice_listening():
        while voice_active:
            try:
                user_input = ruther_ai.voice.listen()
                if user_input and voice_active:
                    socketio.emit('voice_recognized', {'text': user_input})
                    try:
                        response = ruther_ai.process_command(user_input)
                        if voice_active:  # Check if still active before speaking
                            socketio.emit('voice_response', {
                                'user_message': user_input,
                                'ai_response': response
                            })
                            # Use a separate thread for speaking to avoid blocking
                            speak_thread = threading.Thread(target=lambda: ruther_ai.voice.speak(response))
                            speak_thread.daemon = True
                            speak_thread.start()
                    except Exception as e:
                        print(f"Error processing command: {e}")
                elif not voice_active:
                    break
                else:
                    if voice_active:
                        socketio.emit('voice_error', {'error': 'Could not understand audio'})
            except Exception as e:
                print(f"Voice listening error: {e}")
                if voice_active:
                    socketio.emit('voice_error', {'error': f'Voice error: {str(e)}'})

    voice_thread = threading.Thread(target=continuous_voice_listening)
    voice_thread.daemon = True
    voice_thread.start()

@socketio.on('stop_voice')
def handle_stop_voice():
    global voice_thread, voice_active
    voice_active = False
    if voice_thread and voice_thread.is_alive():
        voice_thread.join(timeout=1)  # Wait briefly for thread to end
    socketio.emit('voice_status', {'status': 'idle'})

def find_free_port():
    """Find a free port to use for the Flask app"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        s.listen(1)
        port = s.getsockname()[1]
        return port

if __name__ == '__main__':
    # Find an available port
    port = find_free_port()

    print("\n" + "="*60)
    print("RUTHER AI - Web Interface")
    print("="*60)
    print(f"Open http://localhost:{port} in your browser")
    print("="*60 + "\n")

    socketio.run(app, host='0.0.0.0', port=port, debug=False)
