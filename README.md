# Ruther AI

A JARVIS-like AI chatbot built with Python featuring voice interface, Mistral AI integration, and various system controls.

## Features

- **Gemini AI Integration**: Uses Google's free Gemini AI for intelligent conversations
- **Voice Interface**: Continuous speech recognition and text-to-speech responses
- **Environmental Controls**: Shutdown, reboot, and sleep system commands
- **Web Searching**: Search Google and Brave directly from the chat
- **Local Chat Storage**: SQLite database for persistent conversation history
- **GUI**: Tkinter-based chat interface with real-time conversation display

## Setup

1. **Clone or download the project files** into a directory called "Ruther AI/"

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up Gemini API Key**:
   - Get a free API key from [Google AI Studio](https://makersuite.google.com/app/apikey)
   - Edit `config.py` and replace `"your_gemini_api_key_here"` with your actual API key
   - No costs for basic usage (first 60 requests per minute free, then very low rates)
   - No expiration or credit card required

4. **Optional: Porcupine Wake Word**:
   - The application currently falls back to voice input mode for simplicity
   - To enable wake word detection, get a free Porcupine access key from [Picovoice Console](https://console.picovoice.ai/)
   - Update the code to use the access key instead of raising ImportError

## Usage

The application now comes in two interfaces:

### 1. Desktop Application (Terminal)
Run `python main.py` for the traditional terminal interface.

### 2. Web Application (Recommended)
Run `python app.py` to start the web server, then open http://localhost:5000.

**Web Interface Features:**
- **Beautiful Animated UI**: Modern gradient design with smooth animations
- **Real-time Chat**: Instant message updates with Socket.IO
- **Voice Controls**: Click the voice button for voice input
- **Live Status**: Visual indicators for listening/processing states
- **Chat History**: Date-wise filtering of conversation history
- **Responsive Design**: Works on desktop and mobile devices

### Available Commands

#### Voice/Text Input:
- **Text**: Type messages in the input field or voice button
- **Voice**: Click the voice button and speak your commands

#### System Controls:
- "shutdown" or "shut down" - Shut down the system
- "reboot" or "restart" - Reboot the system
- "sleep" - Put system to sleep

#### Search Commands:
- "search google [query]" - Search Google and get top 5 results
- "search brave [query]" - Search Brave and get top 5 results

#### Intelligent Chat:
- Any conversation with Google's Gemini AI
- Context-aware responses and natural conversation

### Chat History Features

**Date-wise Access:**
- Use the date filter in the sidebar to view chats by date range
- Filter conversations from specific time periods

## File Structure

```
Ruther AI/
├── main.py              # Desktop terminal application
├── app.py               # Web server application
├── config.py            # API key configuration
├── requirements.txt      # Python dependencies
├── templates/
│   └── index.html       # Web interface template
├── ruther_chat.db        # SQLite database for chat history (created automatically)
└── README.md             # This file
```

## Classes Overview

- **ChatStorage**: Handles SQLite database operations for chat persistence
- **VoiceInterface**: Manages speech recognition and text-to-speech
- **EnvironmentalControls**: System shutdown/reboot/sleep functions
- **DataFetcher**: Google and Brave search functionality
- **RutherAI**: Main class integrating all components

## Requirements

- Python 3.7+
- Internet connection for Mistral API and web searches
- Microphone for voice input (optional)
- Speakers/headphones for voice output (optional)

## Troubleshooting

1. **Gemini API Key Error**: Make sure the `GEMINI_API_KEY` is set in config.py
2. **Speech Recognition Errors**: Check microphone permissions and internet connection
3. **Voice Mode Issues**: Make sure your microphone is working and not muted
4. **GUI Not Appearing**: Say "show gui" or check if the window is minimized
5. **Web Search Failures**: May be due to website changes; consider using APIs instead

## Future Enhancements

- Voice activity detection
- Custom wake words (requires Porcupine account)
- Plugin system for additional commands
- Integration with smart home devices
- Encrypted chat storage
