import os
import sys
import threading
import time
import json
import sqlite3
import requests
from bs4 import BeautifulSoup
import tkinter as tk
from tkinter import scrolledtext, END
import speech_recognition as sr
import pyttsx3
from pvporcupine import create
from pvrecorder import PvRecorder
import subprocess
import google.generativeai as genai
from config import GEMINI_API_KEY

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
                    ai_response TEXT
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
            return cursor.fetchall()[::-1]  # Reverse to get chronological order

class VoiceInterface:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.engine = pyttsx3.init()
        self.is_listening = False

    def speak(self, text):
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

    @staticmethod
    def reboot():
        if os.name == 'nt':  # Windows
            subprocess.call("shutdown /r /t 0", shell=True)
        else:
            subprocess.call("sudo reboot", shell=True)

    @staticmethod
    def sleep():
        if os.name == 'nt':  # Windows
            subprocess.call("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
        else:
            subprocess.call("systemctl suspend", shell=True)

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
        self.gui = None

    def initialize_wake_word_detection(self):
        try:
            # Initialize Porcupine wake word detection
            # For free tier, access_key is required but keywords must be replaced with access_key
            # We'll use a simpler approach or fallback to text mode
            raise ImportError("Porcupine requires access key")
        except:
            raise ImportError("Porcupine wake word detection not available")

    def _listen_for_wake_word(self):
        self.recorder.start()
        print("Wake word detection active. Say 'Hey Ruther' to activate.")
        try:
            while True:
                pcm = self.recorder.read()
                result = self.porcupine.process(pcm)
                if result >= 0:  # Wake word detected
                    print("Wake word detected!")
                    self.is_awake = True
                    self.show_gui()
                    break
        except Exception as e:
            print(f"Wake word detection error: {e}")
        finally:
            self.recorder.stop()

    def show_gui(self):
        self.gui = tk.Tk()
        self.gui.title("Ruther AI")
        self.gui.geometry("600x400")

        # Chat history display
        self.chat_display = scrolledtext.ScrolledText(self.gui, wrap=tk.WORD, state='disabled')
        self.chat_display.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Input field
        self.input_field = tk.Entry(self.gui)
        self.input_field.pack(fill=tk.X, padx=10, pady=(0,10))
        self.input_field.bind("<Return>", self._on_enter)

        # Send button
        send_button = tk.Button(self.gui, text="Send", command=self._process_input)
        send_button.pack(padx=10, pady=(0,10))

        # Load chat history
        self._load_chat_history()

        self.gui.mainloop()

    def _load_chat_history(self):
        history = self.chat_storage.get_chat_history()
        self.chat_display.config(state='normal')
        self.chat_display.delete(1.0, END)
        for user_msg, ai_response, timestamp in history:
            self.chat_display.insert(END, f"You ({timestamp}): {user_msg}\n")
            self.chat_display.insert(END, f"Ruther ({timestamp}): {ai_response}\n\n")
        self.chat_display.config(state='disabled')
        self.chat_display.yview(END)

    def _on_enter(self, event):
        self._process_input()

    def _process_input(self):
        user_input = self.input_field.get().strip()
        if not user_input:
            return

        self.input_field.delete(0, END)

        # Add user message to chat
        self.chat_display.config(state='normal')
        self.chat_display.insert(END, f"You: {user_input}\n")
        self.chat_display.config(state='disabled')
        self.chat_display.yview(END)

        # Process command
        response = self.process_command(user_input)

        # Add AI response to chat
        self.chat_display.config(state='normal')
        self.chat_display.insert(END, f"Ruther: {response}\n\n")
        self.chat_display.config(state='disabled')
        self.chat_display.yview(END)

    def process_command(self, command):
        command_lower = command.lower()

        # Handle UI commands
        if "show gui" in command_lower or "open gui" in command_lower:
            if not self.gui:
                gui_thread = threading.Thread(target=self.show_gui)
                gui_thread.daemon = True
                gui_thread.start()
                time.sleep(1)  # Give GUI time to initialize
            return "Opening GUI interface."

        # Handle environmental controls
        if "shutdown" in command_lower or "shut down" in command_lower:
            self.env_controls.shutdown()
            return "Shutting down the system..."
        elif "reboot" in command_lower or "restart" in command_lower:
            self.env_controls.reboot()
            return "Rebooting the system..."
        elif "sleep" in command_lower:
            self.env_controls.sleep()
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
            print(f"Processing command: {command}")
            response = self.chat_with_gemini(command)
            print(f"Generated response: {response}")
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
            return response_text
        except Exception as e:
            return f"Error communicating with Gemini: {e}"

def main():
    print("\n" + "="*50)
    print("RUTHER AI - JARVIS-like Voice Assistant")
    print("="*50)
    print("Voice Mode: Say 'exit' to stop, 'show gui' for interface.")
    print("="*50 + "\n")

    ruther = RutherAI()

    # Start GUI in background thread
    gui_thread = threading.Thread(target=ruther.show_gui)
    gui_thread.daemon = True
    gui_thread.start()

    time.sleep(1)  # Give GUI time to initialize

    voice_mode(ruther)

def voice_mode(ruther):
    print("Voice Mode: Always listening... Say 'exit' to quit voice mode.")

    while True:
        print("Listening...")
        user_input = ruther.voice.listen()

        if user_input:
            print(f"You said: {user_input}")

            if user_input.lower() in ['exit', 'quit']:
                print("Exiting voice mode.")
                break

            response = ruther.process_command(user_input)
            print(f"Ruther: {response}")
            ruther.voice.speak(response)
        else:
            print("Sorry, I didn't catch that. Please try again.")

def text_mode(ruther):
    print("Text Mode: Type your messages. Type 'quit' or 'exit' to quit.")

    while True:
        user_input = input("You: ")
        if user_input.lower() in ['quit', 'exit']:
            break

        response = ruther.chat_with_mistral(user_input)
        print(f"Ruther: {response}")

if __name__ == "__main__":
    main()
