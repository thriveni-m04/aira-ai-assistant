import speech_recognition as sr
import pyttsx3
import os
import pyautogui
import psutil
import datetime
import webbrowser
import re
import cv2
import numpy as np
import keyboard
import pygetwindow as gw
from collections import defaultdict
import nltk
from nltk.tokenize import word_tokenize, sent_tokenize
import wikipedia
import time
from flask import Flask, request, jsonify
from flask_cors import CORS
import threading

# Take a screenshot
screenshot = pyautogui.screenshot()

# Save the screenshot
screenshot.save("test_screenshot.png")
print("Screenshot saved successfully!")

# Initialize NLP resources
nltk.download('punkt', quiet=True)
nltk.download('stopwords', quiet=True)

class Aira:
    def __init__(self):
        self.engine = pyttsx3.init()
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()
        self.setup_voice_engine()
        
        # Face and eye detection setup (OpenCV Haar cascades)
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        self.eye_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_eye.xml'
        )
        self.cap = cv2.VideoCapture(0)
        self.screen_width, self.screen_height = pyautogui.size()
        self.eye_control_active = False
        self.last_eye_movement_time = datetime.datetime.now()
        
        # Voice typing control
        self.voice_typing_active = False
        self.current_focused_window = None

        # Application database
        self.app_db = {
            'notepad': {'path': 'notepad', 'close': 'notepad.exe'},
            'chrome': {'path': 'start chrome', 'close': 'chrome.exe'},
            'word': {'path': 'winword', 'close': 'winword.exe'},
            'calculator': {'path': 'calc', 'close': 'calculator.exe'},
            'spotify': {'path': 'spotify', 'close': 'spotify.exe'},
            'youtube': {'path': 'start https://youtube.com', 'close': 'chrome.exe'},
            'netflix': {'path': 'start https://netflix.com', 'close': 'chrome.exe'},
            'prime video': {'path': 'start https://primevideo.com', 'close': 'chrome.exe'},
            'disney plus': {'path': 'start https://disneyplus.com', 'close': 'chrome.exe'}
        }

        # System commands
        self.sys_commands = {
            'shutdown': 'shutdown /s /t 1',
            'restart': 'shutdown /r /t 1',
            'lock': 'rundll32.exe user32.dll,LockWorkStation',
            'sleep': 'rundll32.exe powrprof.dll,SetSuspendState 0,1,0'
        }

        # Screen recording and screenshot setup
        self.recording = False
        self.recording_thread = None

    def setup_voice_engine(self):
        """Configure voice engine settings with female voice"""
        voices = self.engine.getProperty('voices')
        # More robust voice selection
        female_voices = [v for v in voices if 'female' in v.name.lower() or 'zira' in v.name.lower()]
        if female_voices:
            self.engine.setProperty('voice', female_voices[0].id)
        else:
            self.engine.setProperty('voice', voices[1].id)  # Fallback to the second voice
        self.engine.setProperty('rate', 150)

    def speak(self, text):
        """Convert text to speech"""
        print(f"Aira: {text}")
        self.engine.say(text)
        self.engine.runAndWait()

    def listen(self):
        """Listen to user voice input"""
        with self.microphone as source:
            print("Listening...")
            self.recognizer.adjust_for_ambient_noise(source)
            try:
                audio = self.recognizer.listen(source, timeout=5)
            except sr.WaitTimeoutError:
                return ""

        try:
            print("Recognizing...")
            query = self.recognizer.recognize_google(audio).lower()
            print(f"You: {query}")
            return query
        except sr.UnknownValueError:
            self.speak("I didn't catch that. Could you repeat?")
            return ""
        except sr.RequestError:
            self.speak("Sorry, my speech service is down. Please try typing your command.")
            return ""
        except Exception as e:
            self.speak(f"An error occurred: {str(e)}")
            return ""

    def process_text_input(self, text):
        """Process text input from any source"""
        if not text:
            return "No command received"
            
        text = text.lower()
        
        # Check for eye control commands
        if 'eye control' in text or 'eye tracking' in text:
            if 'start' in text or 'activate' in text or 'on' in text:
                self.toggle_eye_control(True)
                return "Eye control activated. Look at the screen to move the mouse."
            elif 'stop' in text or 'deactivate' in text or 'off' in text:
                self.toggle_eye_control(False)
                return "Eye control deactivated."
        
        # Check for voice typing commands
        elif 'voice typing' in text or 'voice type' in text:
            if 'start' in text or 'activate' in text or 'on' in text:
                self.toggle_voice_typing(True)
                return "Voice typing activated. Speak to type in the current window."
            elif 'stop' in text or 'deactivate' in text or 'off' in text:
                self.toggle_voice_typing(False)
                return "Voice typing deactivated."
        
        # Check for screenshot commands
        elif 'screenshot' in text:
            return self.take_screenshot()
        
        # Check for screen recording commands
        elif 'screen recording' in text:
            if 'start' in text or 'activate' in text or 'on' in text:
                return self.start_screen_recording()
            elif 'stop' in text or 'deactivate' in text or 'off' in text:
                return self.stop_screen_recording()
        
        # Process other commands
        return self.process_command(text)

    def toggle_eye_control(self, activate):
        """Enable or disable eye control"""
        self.eye_control_active = activate
        if activate:
            self.last_eye_movement_time = datetime.datetime.now()
            # Start a thread for eye tracking
            threading.Thread(target=self.eye_tracking_loop, daemon=True).start()

    def toggle_voice_typing(self, activate):
        """Enable or disable voice typing"""
        self.voice_typing_active = activate
        if activate:
            try:
                self.current_focused_window = gw.getActiveWindow().title
                return f"Voice typing activated for {self.current_focused_window}."
            except Exception as e:
                return "Could not detect the current window. Voice typing may not work properly."
        return "Voice typing deactivated."

    def eye_tracking_loop(self):
        """Track eye movements and control mouse"""
        while self.eye_control_active:
            success, image = self.cap.read()
            if not success:
                continue

            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
            
            for (x, y, w, h) in faces:
                roi_gray = gray[y:y+h, x:x+w]
                eyes = self.eye_cascade.detectMultiScale(roi_gray)
                
                if len(eyes) >= 2:  # At least two eyes detected
                    # Get first two eyes (simplified approach)
                    (ex1, ey1, ew1, eh1) = eyes[0]
                    (ex2, ey2, ew2, eh2) = eyes[1]
                    
                    # Calculate center between eyes
                    eye_center_x = x + (ex1 + ex2 + ew1 + ew2) / 4
                    eye_center_y = y + (ey1 + ey2 + eh1 + eh2) / 4
                    
                    # Map to screen coordinates
                    screen_x = int(np.interp(eye_center_x, [0, image.shape[1]], [0, self.screen_width]))
                    screen_y = int(np.interp(eye_center_y, [0, image.shape[0]], [0, self.screen_height]))
                    
                    # Smooth the movement
                    current_x, current_y = pyautogui.position()
                    smooth_x = current_x + (screen_x - current_x) / 5
                    smooth_y = current_y + (screen_y - current_y) / 5
                    
                    pyautogui.moveTo(smooth_x, smooth_y)
                    self.last_eye_movement_time = datetime.datetime.now()
            
            # Deactivate after 10 seconds of inactivity
            if (datetime.datetime.now() - self.last_eye_movement_time).seconds > 10:
                self.eye_control_active = False
                return "Eye control deactivated due to inactivity."

    def voice_type(self, text):
        """Type text using keyboard input"""
        if not self.voice_typing_active:
            return False
        
        try:
            keyboard.write(text)
            return True
        except Exception as e:
            print(f"Voice typing error: {str(e)}")
            return False

    def answer_question(self, question):
        """Fallback method to answer questions"""
        try:
            # Try Wikipedia first
            summary = wikipedia.summary(question, sentences=2)
            return f"According to Wikipedia: {summary}"
        except wikipedia.exceptions.DisambiguationError:
            return "There are several possible answers. Could you be more specific?"
        except wikipedia.exceptions.PageError:
            # If Wikipedia fails, do a web search
            webbrowser.open(f"https://www.google.com/search?q={question}")
            return f"I couldn't find an exact answer, but I've opened a web search for {question}"
        except Exception:
            return "I'm having trouble finding that information. Maybe try rephrasing your question?"

    def open_application(self, app_name):
        """Open specified application"""
        try:
            if app_name in self.app_db:
                os.system(self.app_db[app_name]['path'])
                return f"Opening {app_name}"
            
            # Try to open directly if not in database
            os.system(f'start {app_name}')
            return f"Attempting to open {app_name}"
        except Exception as e:
            return f"Failed to open {app_name}: {str(e)}"

    def close_application(self, app_name):
        """Close specified application"""
        try:
            if app_name in self.app_db:
                os.system(f'taskkill /f /im {self.app_db[app_name]["close"]}')
                return f"Closed {app_name}"
            
            # Try to close by process name
            os.system(f'taskkill /f /im {app_name}.exe')
            return f"Attempted to close {app_name}"
        except Exception as e:
            return f"Failed to close {app_name}: {str(e)}"

    def system_command(self, command):
        """Execute system commands"""
        if command in self.sys_commands:
            os.system(self.sys_commands[command])
            return f"Executing {command}"
        return f"Unknown system command: {command}"

    def volume_control(self, action):
        """Control system volume"""
        try:
            if action == 'up':
                pyautogui.press('volumeup')
                return "Volume increased"
            elif action == 'down':
                pyautogui.press('volumedown')
                return "Volume decreased"
            elif action == 'mute':
                pyautogui.press('volumemute')
                return "Sound muted"
            return "Invalid volume command"
        except Exception as e:
            return f"Volume control failed: {str(e)}"

    def web_search(self, query):
        """Search the web"""
        try:
            query = query.replace('search', '').strip()
            webbrowser.open(f"https://www.google.com/search?q={query}")
            return f"Searching for {query}"
        except Exception as e:
            return f"Search failed: {str(e)}"

    def get_time_date(self, request):
        """Get current time or date"""
        try:
            if 'time' in request:
                return f"The time is {datetime.datetime.now().strftime('%I:%M %p')}"
            elif 'date' in request:
                return f"Today is {datetime.datetime.now().strftime('%B %d, %Y')}"
            return "Please specify time or date"
        except Exception as e:
            return f"Failed to get time/date: {str(e)}"

    def system_info(self):
        """Get system information"""
        try:
            cpu = psutil.cpu_percent()
            battery = psutil.sensors_battery()
            status = "plugged in" if battery.power_plugged else "not plugged in"
            return (f"CPU usage: {cpu}%, "
                    f"Battery: {battery.percent}% ({status})")
        except Exception as e:
            return f"Failed to get system info: {str(e)}"

    def summarize_text(self, text):
        """Summarize provided text"""
        try:
            if len(text.split()) < 20:  # Too short to summarize
                return "The text is too short to summarize effectively."
                
            sentences = sent_tokenize(text)
            if len(sentences) <= 3:
                return text
                
            word_frequencies = defaultdict(int)
            for word in word_tokenize(text.lower()):
                if word not in nltk.corpus.stopwords.words('english'):
                    word_frequencies[word] += 1
            
            sentence_scores = {}
            for i, sentence in enumerate(sentences):
                for word in word_tokenize(sentence.lower()):
                    if word in word_frequencies:
                        sentence_scores[i] = sentence_scores.get(i, 0) + word_frequencies[word]
            
            top_sentences = sorted(sentence_scores.items(), 
                                 key=lambda x: x[1], reverse=True)[:3]
            top_sentences = sorted([x[0] for x in top_sentences])
            
            summary = ' '.join([sentences[i] for i in top_sentences])
            return f"Summary: {summary}"
        except Exception as e:
            return f"Summarization failed: {str(e)}"

    def take_screenshot(self):
        """Take a screenshot of the current screen."""
        try:
            screenshot = pyautogui.screenshot()
            screenshot_path = os.path.join(os.getcwd(), "screenshot.png")
            screenshot.save(screenshot_path)
            return f"Screenshot saved at {screenshot_path}"
        except Exception as e:
            return f"Failed to take screenshot: {str(e)}"

    def start_screen_recording(self):
        """Start screen recording."""
        if self.recording:
            return "Screen recording is already in progress."

        self.recording = True
        self.recording_thread = threading.Thread(target=self._record_screen, daemon=True)
        self.recording_thread.start()
        return "Screen recording started."

    def stop_screen_recording(self):
        """Stop screen recording."""
        if not self.recording:
            return "No screen recording is in progress."

        self.recording = False
        return "Screen recording stopped. Video saved as 'screen_recording.avi'."

    def _record_screen(self):
        """Record the screen."""
        screen_size = pyautogui.size()
        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        out = cv2.VideoWriter("screen_recording.avi", fourcc, 20.0, screen_size)

        while self.recording:
            img = pyautogui.screenshot()
            frame = np.array(img)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            out.write(frame)

        out.release()

    def process_command(self, command):
        """Process and execute user commands"""
        if not command:
            return "No command received"
            
        command = command.lower()
        
        # First try voice typing if active
        if self.voice_typing_active and not any(cmd in command for cmd in ['stop', 'deactivate', 'off']):
            if self.voice_type(command):
                return f"Typed: {command}"
        
        # Application control
        if 'open' in command:
            for app in self.app_db:
                if app in command:
                    return self.open_application(app)
            app = command.replace('open', '').strip()
            return self.open_application(app)
            
        elif 'close' in command:
            for app in self.app_db:
                if app in command:
                    return self.close_application(app)
            app = command.replace('close', '').strip()
            return self.close_application(app)
        
        # System commands
        elif any(cmd in command for cmd in self.sys_commands):
            for cmd in self.sys_commands:
                if cmd in command:
                    return self.system_command(cmd)
        
        # Volume control
        elif 'volume' in command or 'mute' in command:
            if 'up' in command:
                return self.volume_control('up')
            elif 'down' in command:
                return self.volume_control('down')
            elif 'mute' in command:
                return self.volume_control('mute')
        
        # Web search
        elif 'search' in command:
            return self.web_search(command)
        
        # Time/date
        elif 'time' in command or 'date' in command:
            return self.get_time_date(command)
        
        # System info
        elif 'cpu' in command or 'battery' in command:
            return self.system_info()
        
        # Summarization
        elif 'summarize' in command:
            text = command.replace('summarize', '').strip()
            if not text:
                return "Please provide text to summarize after the command"
            return self.summarize_text(text)
        
        # For all other queries
        else:
            return self.answer_question(command)

    def run(self):
        """Main execution loop for the assistant"""
        self.speak("Aira at your service. How can I help you?")
        
        while True:
            try:
                # Check for keyboard input
                if keyboard.is_pressed('ctrl+alt+v'):
                    self.toggle_voice_typing(not self.voice_typing_active)
                    while keyboard.is_pressed('ctrl+alt+v'):
                        pass  # Wait for key release
                
                # Listen for voice commands
                command = self.listen()
                if command:
                    if any(word in command for word in ['exit', 'quit', 'goodbye']):
                        self.speak("Goodbye!")
                        break
                        
                    response = self.process_text_input(command)
                    self.speak(response)
            except KeyboardInterrupt:
                self.speak("Shutting down Aira")
                break
            except Exception as e:
                self.speak(f"An unexpected error occurred: {str(e)}")
                continue
            finally:
                if self.cap:
                    self.cap.release()
                cv2.destroyAllWindows()

# Flask API Setup
app = Flask(__name__)
CORS(app)

assistant = Aira()

@app.route('/api/process_command', methods=['POST'])
def process_command():
    data = request.json
    command = data.get('command', '')
    if not command:
        return jsonify({'response': "No command received"})
    
    response = assistant.process_text_input(command)
    return jsonify({'response': response})

@app.route('/api/screenshot', methods=['POST'])
def screenshot():
    response = assistant.take_screenshot()
    return jsonify({'response': response})

@app.route('/api/start_recording', methods=['POST'])
def start_recording():
    response = assistant.start_screen_recording()
    return jsonify({'response': response})

@app.route('/api/stop_recording', methods=['POST'])
def stop_recording():
    response = assistant.stop_screen_recording()
    return jsonify({'response': response})

if __name__ == '__main__':
    app.run(port=5000, debug=True)