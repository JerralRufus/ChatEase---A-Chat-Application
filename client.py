import tkinter as tk
from datetime import datetime
from deep_translator import GoogleTranslator
from tkinter import messagebox, filedialog
import os
from playsound import playsound
from gtts import gTTS
import socket
import threading
import speech_recognition as sr
from PIL import Image, ImageTk
import mysql.connector
import traceback
import struct
import numpy as np
import cv2
import time
import pyaudio
import wave
from dotenv import load_dotenv

load_dotenv()
DB_PASSWORD = os.getenv("DB_PASSWORD")


HOST = 'localhost'
PORT = 8000
client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
is_connected = False
username = None
email = None
room_id = None
receive_thread = None
root = None
message_frame = None
canvas = None

db_config = {
    'user': 'root',
    'password': DB_PASSWORD ,
    'host': 'localhost',
    'database': 'chat_app'
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

def resize_image(image_path, size=(132, 42)):
    try:
        img = Image.open(image_path)
        img = img.resize(size, Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)
    except Exception as e:
        print(f"Error loading or resizing image {image_path}: {e}")
        return None

def add_message(message_frame, canvas, text, is_sent=True):
    time_sent = datetime.now().strftime("%H:%M:%S")
    max_width = 70
    anchor = 'e' if is_sent else 'w'
    bg_color = "#3498DB" if is_sent else "#2ECC71"
    fg_color = "#FFFFFF"
    bubble_frame = tk.Frame(message_frame, bg=bg_color, bd=2, relief="raised")
    bubble_frame.pack(anchor=anchor, padx=10, pady=5)
    text_label = tk.Label(bubble_frame, text=text, font=("Arial", 15), bg=bg_color, fg=fg_color, anchor='w', justify='left', wraplength=max_width * 10, padx=10, pady=5)
    text_label.pack()
    time_label = tk.Label(message_frame, text=time_sent, font=("Arial", 10), bg="#ECF0F1", fg="#7F8C8D", anchor=anchor)
    time_label.pack(anchor=anchor, padx=10, pady=(0, 10))
    canvas.update_idletasks()
    canvas.yview_moveto(1.0)

def show_login_page():
    global client_socket, root
    if root and root.winfo_exists():
        root.destroy()
    root = tk.Tk()
    root.title("Chat App Login")
    root.geometry("400x500")
    root.configure(bg="#2C3E50")

    def on_sign_in():
        global client_socket, username, email, is_connected
        username_input = username_entry.get()
        password_input = password_entry.get()
        if not username_input or not password_input:
            messagebox.showwarning("Warning", "Please enter username and password.")
            return
        try:
            if not is_connected:
                client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                client_socket.connect((HOST, PORT))
                is_connected = True
            client_socket.send(f"LOGIN|{username_input}|{password_input}".encode('utf-8'))
            response = client_socket.recv(1024).decode('utf-8')
            print(f"Received response: {response}")
            try:
                action, message = response.split('|')
            except ValueError:
                action, message = "ERROR", f"Invalid server response: {response}"
            if action == "SUCCESS":
                username = username_input
                db = get_db_connection()
                cursor = db.cursor(dictionary=True)
                cursor.execute("SELECT email FROM users WHERE username = %s", (username,))
                user = cursor.fetchone()
                db.close()
                email = user['email'] if user else "Unknown"
                root.destroy()
                show_room_page()
            else:
                messagebox.showerror("Error", message)
                client_socket.close()
                client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                is_connected = False
        except Exception as e:
            messagebox.showerror("Error", f"Failed to connect to server: {e}")
            is_connected = False

    def on_create_account():
        root.destroy()
        show_register_page()

    login_icon = resize_image("icons/login.png")
    register_icon = resize_image("icons/register.png")

    tk.Label(root, text="Chat App", font=("Arial", 24, "bold"), bg="#2C3E50", fg="#ECF0F1").pack(pady=20)

    frame = tk.Frame(root, bg="#2C3E50")
    frame.pack(pady=10)

    tk.Label(frame, text="Username:", font=("Arial", 14), bg="#2C3E50", fg="#ECF0F1").pack(anchor='w')
    username_entry = tk.Entry(frame, font=("Arial", 14), bg="#ECF0F1", fg="#2C3E50", relief="flat", bd=2)
    username_entry.pack(fill=tk.X, pady=5)

    tk.Label(frame, text="Password:", font=("Arial", 14), bg="#2C3E50", fg="#ECF0F1").pack(anchor='w')
    password_entry = tk.Entry(frame, font=("Arial", 14), bg="#ECF0F1", fg="#2C3E50", relief="flat", bd=2, show="*")
    password_entry.pack(fill=tk.X, pady=5)

    tk.Button(root, image=login_icon, bg="#E74C3C", activebackground="#C0392B", relief="flat", command=on_sign_in).pack(pady=20)
    root.login_icon = login_icon

    tk.Button(root, image=register_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", command=on_create_account).pack(pady=10)
    root.register_icon = register_icon

    root.mainloop()

def show_register_page():
    global client_socket, root
    root = tk.Tk()
    root.title("Create Account")
    root.geometry("400x600")
    root.configure(bg="#2C3E50")

    def request_otp():
        global client_socket, is_connected
        username_input = username_entry.get()
        email_input = email_entry.get()
        password_input = password_entry.get()
        if not username_input or not email_input or not password_input:
            messagebox.showwarning("Warning", "Please fill all fields.")
            return
        if '@' not in email_input:
            messagebox.showwarning("Warning", "Please enter a valid email.")
            return
        try:
            if not is_connected:
                client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                client_socket.connect((HOST, PORT))
                is_connected = True
            print(f"Sending OTP request: REQUEST_OTP|{username_input}|{email_input}|{password_input}")
            client_socket.send(f"REQUEST_OTP|{username_input}|{email_input}|{password_input}".encode('utf-8'))
            response = client_socket.recv(1024).decode('utf-8')
            print(f"Received response: {response}")
            try:
                action, message = response.split('|')
            except ValueError:
                action, message = "ERROR", f"Invalid server response: {response}"
            if action == "SUCCESS":
                root.destroy()
                show_otp_page(email_input, username_input, password_input)
            else:
                messagebox.showerror("Error", message)
                client_socket.close()
                client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                is_connected = False
        except Exception as e:
            print(f"Error in request_otp: {e}")
            traceback.print_exc()
            messagebox.showerror("Error", f"Failed to request OTP: {str(e)}")
            is_connected = False

    def back_to_login():
        global client_socket
        root.destroy()
        client_socket.close()
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        show_login_page()

    tk.Label(root, text="Create Account", font=("Arial", 24, "bold"), bg="#2C3E50", fg="#ECF0F1").pack(pady=20)

    frame = tk.Frame(root, bg="#2C3E50")
    frame.pack(pady=10)

    tk.Label(frame, text="Username:", font=("Arial", 14), bg="#2C3E50", fg="#ECF0F1").pack(anchor='w')
    username_entry = tk.Entry(frame, font=("Arial", 14), bg="#ECF0F1", fg="#2C3E50", relief="flat", bd=2)
    username_entry.pack(fill=tk.X, pady=5)

    tk.Label(frame, text="Email:", font=("Arial", 14), bg="#2C3E50", fg="#ECF0F1").pack(anchor='w')
    email_entry = tk.Entry(frame, font=("Arial", 14), bg="#ECF0F1", fg="#2C3E50", relief="flat", bd=2)
    email_entry.pack(fill=tk.X, pady=5)

    tk.Label(frame, text="Password:", font=("Arial", 14), bg="#2C3E50", fg="#ECF0F1").pack(anchor='w')
    password_entry = tk.Entry(frame, font=("Arial", 14), bg="#ECF0F1", fg="#2C3E50", relief="flat", bd=2, show="*")
    password_entry.pack(fill=tk.X, pady=5)

    request_otp_icon = resize_image("icons/otp.png")
    tk.Button(root, image=request_otp_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", command=request_otp).pack(pady=20)
    root.request_otp_icon = request_otp_icon

    tk.Button(root, text="Back to Login", font=("Arial", 12), bg="#ECF0F1", fg="#2C3E50", relief="flat", command=back_to_login).pack(pady=10)

    root.mainloop()

def show_otp_page(email_input, username_input, password_input):
    global client_socket, root
    root = tk.Tk()
    root.title("Verify OTP")
    root.geometry("400x400")
    root.configure(bg="#2C3E50")

    def verify_otp():
        global client_socket, username, email, is_connected
        otp_input = otp_entry.get()
        if not otp_input.isdigit() or len(otp_input) != 6:
            messagebox.showwarning("Warning", "Please enter a valid 6-digit OTP.")
            return
        try:
            client_socket.send(f"REGISTER|{username_input}|{email_input}|{password_input}|{otp_input}".encode('utf-8'))
            response = client_socket.recv(1024).decode('utf-8')
            print(f"Received response: {response}")
            try:
                action, message = response.split('|')
            except ValueError:
                action, message = "ERROR", f"Invalid server response: {response}"
            if action == "SUCCESS":
                username = username_input
                email = email_input
                is_connected = True
                root.destroy()
                show_room_page()
            else:
                messagebox.showerror("Error", message)
                client_socket.close()
                client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                is_connected = False
        except Exception as e:
            messagebox.showerror("Error", f"Failed to verify OTP: {e}")
            is_connected = False

    def back_to_register():
        global client_socket
        root.destroy()
        client_socket.close()
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        show_register_page()

    tk.Label(root, text="Enter OTP", font=("Arial", 24, "bold"), bg="#2C3E50", fg="#ECF0F1").pack(pady=20)
    tk.Label(root, text=f"OTP sent to {email_input}", font=("Arial", 12), bg="#2C3E50", fg="#ECF0F1").pack()

    frame = tk.Frame(root, bg="#2C3E50")
    frame.pack(pady=10)

    otp_entry = tk.Entry(frame, font=("Arial", 14), bg="#ECF0F1", fg="#2C3E50", relief="flat", bd=2)
    otp_entry.pack(fill=tk.X, pady=5)

    verify_otp_icon = resize_image("icons/login.png")
    tk.Button(root, image=verify_otp_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", command=verify_otp).pack(pady=20)
    root.verify_otp_icon = verify_otp_icon

    tk.Button(root, text="Back to Register", font=("Arial", 12), bg="#ECF0F1", fg="#2C3E50", relief="flat", command=back_to_register).pack(pady=10)

    root.mainloop()

def show_room_page():
    global client_socket, room_id, root
    root = tk.Tk()
    root.title("Chat Room")
    root.geometry("400x400")
    root.configure(bg="#2C3E50")

    def create_room():
        global room_id
        room_id_input = room_entry.get().strip()
        if not room_id_input:
            messagebox.showwarning("Warning", "Please enter a room ID.")
            return
        try:
            client_socket.send(f"CREATE_ROOM|{room_id_input}".encode('utf-8'))
            response = client_socket.recv(1024).decode('utf-8')
            print(f"Received response: {response}")
            try:
                action, message = response.split('|')
            except ValueError:
                action, message = "ERROR", f"Invalid server response: {response}"
            if action == "SUCCESS":
                room_id = room_id_input
                root.destroy()
                start_chat()
            else:
                messagebox.showerror("Error", message)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to create room: {e}")
            attempt_reconnect()

    def join_room():
        global room_id
        room_id_input = room_entry.get().strip()
        if not room_id_input:
            messagebox.showwarning("Warning", "Please enter a room ID.")
            return
        try:
            client_socket.send(f"JOIN_ROOM|{room_id_input}".encode('utf-8'))
            response = client_socket.recv(1024).decode('utf-8')
            print(f"Received response: {response}")
            try:
                action, message = response.split('|')
            except ValueError:
                action, message = "ERROR", f"Invalid server response: {response}"
            if action == "SUCCESS":
                room_id = room_id_input
                root.destroy()
                start_chat()
            else:
                messagebox.showerror("Error", message)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to join room: {e}")
            attempt_reconnect()

    def back_to_login():
        global client_socket, is_connected
        is_connected = False
        root.destroy()
        client_socket.close()
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        show_login_page()

    tk.Label(root, text="Chat Room", font=("Arial", 24, "bold"), bg="#2C3E50", fg="#ECF0F1").pack(pady=20)
    tk.Label(root, text="Enter Room ID:", font=("Arial", 14), bg="#2C3E50", fg="#ECF0F1").pack()

    frame = tk.Frame(root, bg="#2C3E50")
    frame.pack(pady=10)

    room_entry = tk.Entry(frame, font=("Arial", 14), bg="#ECF0F1", fg="#2C3E50", relief="flat", bd=2)
    room_entry.pack(fill=tk.X, pady=5)

    create_room_icon = resize_image("icons/create_room.png")
    tk.Button(root, image=create_room_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", command=create_room).pack(pady=10)
    root.create_room_icon = create_room_icon

    join_room_icon = resize_image("icons/join_room.png")
    tk.Button(root, image=join_room_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", command=join_room).pack(pady=10)
    root.join_room_icon = join_room_icon

    tk.Button(root, text="Back to Login", font=("Arial", 12), bg="#ECF0F1", fg="#2C3E50", relief="flat", command=back_to_login).pack(pady=10)

    root.mainloop()

def attempt_reconnect():
    global is_connected, client_socket, root, receive_thread
    if not is_connected:
        return
    is_connected = False
    if root and root.winfo_exists():
        root.after(0, lambda: messagebox.showwarning("Connection Lost", "Connection to server lost. Attempting to reconnect..."))
    try:
        client_socket.close()
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        client_socket.connect((HOST, PORT))
        client_socket.send(f"LOGIN|{username}|reconnect".encode('utf-8'))
        response = client_socket.recv(1024).decode('utf-8')
        print(f"Reconnect response: {response}")
        if response.startswith("SUCCESS"):
            is_connected = True
            if root and root.winfo_exists():
                root.after(0, lambda: messagebox.showinfo("Reconnected", "Reconnected to server."))
            receive_thread = threading.Thread(target=receive_message, daemon=True)
            receive_thread.start()
            return
    except Exception as e:
        print(f"Reconnection failed: {e}")
    if root and root.winfo_exists():
        root.after(0, lambda: messagebox.showerror("Connection Lost", "Failed to reconnect. Returning to login page."))
        root.after(0, lambda: show_login_page())

def receive_message():
    global is_connected, root, room_id, receive_thread, message_frame, canvas
    last_ping = time.time()
    while is_connected:
        try:
            if time.time() - last_ping > 10:
                print(f"Sending PING for {username} in room {room_id}")
                client_socket.send("PING".encode('utf-8'))
                last_ping = time.time()
            print(f"Waiting to receive message from server for {username} in room {room_id}")
            msg = client_socket.recv(1024)
            if not msg:
                print(f"Server closed connection for {username} in room {room_id}")
                attempt_reconnect()
                break
            try:
                msg_text = msg.decode('utf-8')
                print(f"Received message: {msg_text}")
                if msg_text == "PONG":
                    continue
                if msg_text.startswith('FILE|'):
                    try:
                        _, room, filename, filesize = msg_text.split('|')
                        filesize = int(filesize)
                        if room != room_id:
                            continue
                    except ValueError:
                        print(f"Invalid file metadata: {msg_text}")
                        continue
                    os.makedirs('received_files', exist_ok=True)
                    filepath = os.path.join('received_files', f"{username}_{filename}")
                    received = 0
                    with open(filepath, 'wb') as f:
                        while received < filesize:
                            bytes_to_receive = min(1024, filesize - received)
                            data = client_socket.recv(bytes_to_receive)
                            if not data:
                                print(f"Incomplete file transfer for {filename}")
                                break
                            received += len(data)
                            f.write(data)
                    if received == filesize:
                        if root and root.winfo_exists() and message_frame and canvas:
                            root.after(0, lambda: add_message(message_frame, canvas, f"Received file: {filename}", is_sent=False))
                            root.after(0, lambda: messagebox.showinfo("File Received", f"Saved file: {filepath}"))
                    else:
                        if root and root.winfo_exists() and message_frame and canvas:
                            root.after(0, lambda: add_message(message_frame, canvas, f"Failed to receive file: {filename}", is_sent=False))
                        print(f"File transfer failed: received {received} of {filesize} bytes")
                elif msg_text.startswith('MESSAGE|'):
                    try:
                        parts = msg_text.split('|', 2)
                        if len(parts) != 3:
                            print(f"Invalid message format: {msg_text}")
                            continue
                        _, room, message = parts
                        if room != room_id:
                            continue
                        if root and root.winfo_exists() and message_frame and canvas:
                            root.after(0, lambda: add_message(message_frame, canvas, message, is_sent=False))
                    except ValueError:
                        print(f"Invalid message format: {msg_text}")
                else:
                    print(f"Unhandled message: {msg_text}")
            except UnicodeDecodeError:
                print(f"Error decoding message: Invalid UTF-8 data")
                continue
        except ConnectionResetError as e:
            print(f"Connection reset for {username} in room {room_id}: {e}")
            attempt_reconnect()
            break
        except Exception as e:
            print(f"Error receiving message for {username} in room {room_id}: {e}")
            attempt_reconnect()
            break

def start_chat():
    global root, entry, canvas, message_frame, is_connected, receive_thread, room_id
    root = tk.Tk()
    root.title(f"Chat App - Room {room_id}")
    root.geometry("1300x700")
    root.configure(bg="#2C3E50")

    header_frame = tk.Frame(root, bg="#34495E", height=50)
    header_frame.pack(side=tk.TOP, fill=tk.X)
    header_label = tk.Label(header_frame, text=f"Chat App - Room {room_id}", font=("Arial", 16, "bold"), bg="#34495E", fg="#ECF0F1")
    header_label.pack(side=tk.LEFT, padx=10, pady=10)
    status_label = tk.Label(header_frame, text="Connected", font=("Arial", 12), bg="#34495E", fg="#2ECC71")
    status_label.pack(side=tk.RIGHT, padx=10)

    profile_frame = tk.Frame(header_frame, bg="#34495E")
    profile_frame.pack(side=tk.RIGHT, padx=10)
    tk.Label(profile_frame, text=f"Username: {username}", font=("Arial", 12), bg="#34495E", fg="#ECF0F1").pack(anchor='e')
    tk.Label(profile_frame, text=f"Email: {email}", font=("Arial", 12), bg="#34495E", fg="#ECF0F1").pack(anchor='e')

    canvas_frame = tk.Frame(root, bg="#2C3E50")
    canvas_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=20, pady=10)

    canvas = tk.Canvas(canvas_frame, bg="#ECF0F1", highlightthickness=0)
    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    scrollbar = tk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=canvas.yview, bg="#34495E", troughcolor="#2C3E50")
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

    message_frame = tk.Frame(canvas, bg="#ECF0F1")
    canvas.create_window((0, 0), window=message_frame, anchor='nw', width=1260)

    frame = tk.Frame(root, bg="#2C3E50")
    frame.pack(side=tk.BOTTOM, fill=tk.X, padx=20, pady=10)

    entry = tk.Entry(frame, font=("Arial", 16), bg="#FFFFFF", fg="#2C3E50", relief="flat", bd=2, insertbackground="#2C3E50")
    entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 15), pady=10)

    def send_message():
        global is_connected, room_id, message_frame, canvas
        if not is_connected:
            messagebox.showerror("Error", "Not connected to the server.")
            return
        message = entry.get()
        if message:
            add_message(message_frame, canvas, f"{username}: {message}", is_sent=True)
            try:
                client_socket.send(f"MESSAGE|{room_id}|{message}".encode('utf-8'))
                entry.delete(0, tk.END)
            except Exception as e:
                messagebox.showerror("Error", f"Failed to send message: {e}")
                attempt_reconnect()

    def send_file(file_types=[("All files", "*.*")]):
        global is_connected, room_id, message_frame, canvas
        if not is_connected:
            messagebox.showerror("Error", "Not connected to the server.")
            return
        file_path = filedialog.askopenfilename(filetypes=file_types)
        if not file_path:
            return
        try:
            filename = os.path.basename(file_path)
            filesize = os.path.getsize(file_path)
            metadata = f"FILE|{room_id}|{filename}|{filesize}"
            print(f"Sending metadata: {metadata}")
            client_socket.send(metadata.encode('utf-8'))
            with open(file_path, 'rb') as f:
                while True:
                    data = f.read(1024)
                    if not data:
                        break
                    client_socket.send(data)
            add_message(message_frame, canvas, f"Sent file: {filename}", is_sent=True)
            messagebox.showinfo("Success", f"File {filename} sent successfully")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to send file: {e}")
            attempt_reconnect()

    def send_audio_file():
        audio_types = [("Audio files", "*.mp3 *.wav *.ogg"), ("All files", "*.*")]
        send_file(file_types=audio_types)

    receive_thread = threading.Thread(target=receive_message, daemon=True)
    receive_thread.start()

    def insert_emoji(emoji):
        entry.insert(tk.END, emoji)

    def open_emoji_panel():
        emoji_win = tk.Toplevel(root)
        emoji_win.title("Emoji Panel")
        emoji_win.geometry("250x150")
        emoji_win.configure(bg="#34495E")
        emojis = ["😀", "😂", "😊", "😍", "😎", "👍", "❤️", "🔥", "🎉", "😢"]
        for i, emoji in enumerate(emojis):
            btn = tk.Button(emoji_win, text=emoji, font=("Arial", 14), bg="#ECF0F1", fg="#2C3E50", relief="flat", command=lambda e=emoji: insert_emoji(e), width=3)
            btn.grid(row=i // 5, column=i % 5, padx=5, pady=5)

    def open_translation_panel():
        translate_win = tk.Toplevel(root)
        translate_win.title("Translate Message")
        translate_win.geometry("250x320")
        translate_win.configure(bg="#34495E")
        languages = {"Hindi": "hi", "Bengali": "bn", "Tamil": "ta", "Telugu": "te", "Kannada": "kn", "German": "de", "French": "fr"}
        def translate_entry_text(target_lang):
            original_text = entry.get()
            if original_text.strip() == "":
                messagebox.showwarning("Warning", "No text entered to translate.")
                return
            try:
                translated = GoogleTranslator(source="en", target=target_lang).translate(original_text)
                entry.delete(0, tk.END)
                entry.insert(0, translated)
                translate_win.destroy()
            except Exception as e:
                messagebox.showerror("Translation Error", str(e))
        for idx, (lang_name, code) in enumerate(languages.items()):
            btn = tk.Button(translate_win, text=lang_name, font=("Arial", 12), bg="#ECF0F1", fg="#2C3E50", relief="flat", activebackground="#BDC3C7", command=lambda c=code: translate_entry_text(c), width=25)
            btn.pack(pady=5)

    def convert_entry_text_to_voice():
        text = entry.get().strip()
        if not text:
            messagebox.showwarning("Warning", "Text box is empty!")
            return
        os.makedirs("Voices", exist_ok=True)
        filename = f"voice_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp3"
        filepath = os.path.join("Voices", filename)
        try:
            tts = gTTS(text=text, lang="en", slow=False, tld="com.au")
            tts.save(filepath)
            playsound(filepath)
            entry.delete(0, tk.END)
            messagebox.showinfo("Success", f"Voice saved and played: {filepath}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to convert or play voice.\n{str(e)}")

    def convert_voice_to_text():
        def recognize_speech():
            recognizer = sr.Recognizer()
            with sr.Microphone() as source:
                root.after(0, lambda: messagebox.showinfo("Listening", "Please speak now..."))
                try:
                    recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=5)
                    text = recognizer.recognize_google(audio)
                    root.after(0, lambda: entry.insert(0, text))
                    root.after(0, lambda: messagebox.showinfo("Voice Recognized", "Text has been added to the entry box."))
                except sr.WaitTimeoutError:
                    root.after(0, lambda: messagebox.showerror("Error", "No speech detected within timeout."))
                except sr.UnknownValueError:
                    root.after(0, lambda: messagebox.showerror("Error", "Could not understand the audio."))
                except sr.RequestError as e:
                    root.after(0, lambda: messagebox.showerror("Error", f"Could not request results; {e}"))
                except Exception as e:
                    root.after(0, lambda: messagebox.showerror("Error", f"An error occurred: {e}"))

        threading.Thread(target=recognize_speech, daemon=True).start()

    icon_size = (32, 32)
    button_size = {"width": 40, "height": 40}
    send_icon = resize_image("icons/send.png", icon_size)
    emoji_icon = resize_image("icons/emoji.png", icon_size)
    translate_icon = resize_image("icons/translate.png", icon_size)
    voice_to_text_icon = resize_image("icons/mic.png", icon_size)
    text_to_voice_icon = resize_image("icons/speaker.png", icon_size)
    video_icon = resize_image("icons/video.png", icon_size)
    audio_file_icon = resize_image("icons/audio.png", icon_size)
    doc_icon = resize_image("icons/document.png", icon_size)

    tk.Button(frame, image=send_icon, bg="#E74C3C", activebackground="#C0392B", relief="flat", compound=tk.CENTER, **button_size, command=send_message).pack(side=tk.RIGHT, padx=5, pady=10)
    tk.Button(frame, image=emoji_icon, bg="#F1C40F", activebackground="#D4AC0D", relief="flat", compound=tk.CENTER, **button_size, command=open_emoji_panel).pack(side=tk.RIGHT, padx=5)
    tk.Button(frame, image=translate_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", compound=tk.CENTER, **button_size, command=open_translation_panel).pack(side=tk.RIGHT, padx=5)
    tk.Button(frame, image=voice_to_text_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", compound=tk.CENTER, **button_size, command=convert_voice_to_text).pack(side=tk.RIGHT, padx=5)
    tk.Button(frame, image=text_to_voice_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", compound=tk.CENTER, **button_size, command=convert_entry_text_to_voice).pack(side=tk.RIGHT, padx=5)
    tk.Button(frame, image=video_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", compound=tk.CENTER, **button_size, command=start_video_chat).pack(side=tk.RIGHT, padx=5)
    tk.Button(frame, image=audio_file_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", compound=tk.CENTER, **button_size, command=send_audio_file).pack(side=tk.RIGHT, padx=5)
    tk.Button(frame, image=doc_icon, bg="#3498DB", activebackground="#2980B9", relief="flat", compound=tk.CENTER, **button_size, command=send_file).pack(side=tk.RIGHT, padx=5)

    frame.send_icon = send_icon
    frame.emoji_icon = emoji_icon
    frame.translate_icon = translate_icon
    frame.voice_to_text_icon = voice_to_text_icon
    frame.text_to_voice_icon = text_to_voice_icon
    frame.video_icon = video_icon
    frame.audio_file_icon = audio_file_icon
    frame.doc_icon = doc_icon

    root.mainloop()

def start_video_chat():
    if hasattr(root, '_video_chat_active') and root._video_chat_active:
        messagebox.showinfo("Info", "Video chat is already running")
        return
    root._video_chat_active = True
    threading.Thread(target=video_chat_client, daemon=True).start()

def video_chat_client():
    VIDEO_SERVER_IP = '127.0.0.1'
    VIDEO_SERVER_PORT = 9999
    AUDIO_SERVER_PORT = 10000
    video_win = None
    sock = None
    audio_sock = None
    cap = None
    running = False
    after_id = None
    audio_stream = None
    pyaudio_instance = None

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        audio_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        video_win = tk.Toplevel(root)
        video_win.title("Live Video Chat")
        video_win.geometry("640x580")
        video_win.configure(bg="#2C3E50")

        status_label = tk.Label(video_win, text="⌛ Connecting to servers...", font=("Arial", 12), bg="#2C3E50", fg="yellow")
        status_label.pack(pady=5)

        video_frame = tk.Frame(video_win, bg="black")
        video_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        video_label = tk.Label(video_frame, bg="black")
        video_label.pack(fill=tk.BOTH, expand=True)

        try:
            sock.connect((VIDEO_SERVER_IP, VIDEO_SERVER_PORT))
            audio_sock.connect((VIDEO_SERVER_IP, AUDIO_SERVER_PORT))
            status_label.config(text="✅ Connected to servers", fg="#2ECC71")
        except Exception as e:
            status_label.config(text=f"❌ Connection failed: {str(e)}", fg="#E74C3C")
            root.after(2000, lambda: video_win.destroy() if video_win else None)
            root._video_chat_active = False
            return

        try:
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                raise Exception("Camera not available")
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 30)
        except Exception as e:
            status_label.config(text=f"❌ Camera error: {str(e)}", fg="#E74C3C")
            root.after(2000, lambda: video_win.destroy() if video_win else None)
            root._video_chat_active = False
            return

        try:
            pyaudio_instance = pyaudio.PyAudio()
            FORMAT = pyaudio.paInt16
            CHANNELS = 1
            RATE = 44100
            CHUNK = 1024
            audio_stream = pyaudio_instance.open(
                format=FORMAT,
                channels=CHANNELS,
                rate=RATE,
                output=True,
                frames_per_buffer=CHUNK
            )
        except Exception as e:
            status_label.config(text=f"❌ Audio initialization failed: {str(e)}", fg="#E74C3C")
            root.after(2000, lambda: video_win.destroy() if video_win else None)
            root._video_chat_active = False
            return

        running = True

        def close_video_chat():
            nonlocal cap, sock, audio_sock, running, after_id, audio_stream, pyaudio_instance
            running = False
            if after_id:
                try:
                    video_win.after_cancel(after_id)
                except:
                    pass
            if cap and cap.isOpened():
                try:
                    cap.release()
                except Exception as e:
                    print(f"Error releasing camera: {e}")
            if sock:
                try:
                    sock.close()
                except Exception as e:
                    print(f"Error closing video socket: {e}")
            if audio_sock:
                try:
                    audio_sock.close()
                except Exception as e:
                    print(f"Error closing audio socket: {e}")
            if audio_stream:
                try:
                    audio_stream.stop_stream()
                    audio_stream.close()
                except Exception as e:
                    print(f"Error closing audio stream: {e}")
            if pyaudio_instance:
                try:
                    pyaudio_instance.terminate()
                except Exception as e:
                    print(f"Error terminating PyAudio: {e}")
            if video_win:
                try:
                    video_win.destroy()
                except Exception as e:
                    print(f"Error destroying video window: {e}")
            root._video_chat_active = False

        video_win.protocol("WM_DELETE_WINDOW", close_video_chat)

        stop_btn = tk.Button(video_win, text="⏹ Stop Video Chat", font=("Arial", 12), bg="#E74C3C", fg="white", command=close_video_chat)
        stop_btn.pack(pady=10)

        def update_video_frame():
            nonlocal sock, video_label, running, after_id
            if not running:
                return
            try:
                length_bytes = sock.recv(4)
                if not length_bytes:
                    raise ConnectionError("Server disconnected")
                length = struct.unpack('!I', length_bytes)[0]
                if length > 1000000:
                    raise ValueError("Invalid frame size")
                data = bytearray()
                while len(data) < length:
                    packet = sock.recv(min(65536, length - len(data)))
                    if not packet:
                        raise ConnectionError("Incomplete frame data")
                    data.extend(packet)
                frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                if frame is not None:
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    img = Image.fromarray(frame)
                    img_width, img_height = img.size
                    ratio = min(video_frame.winfo_width()/img_width, video_frame.winfo_height()/img_height)
                    new_size = (int(img_width*ratio), int(img_height*ratio))
                    img = img.resize(new_size, Image.Resampling.LANCZOS)
                    imgtk = ImageTk.PhotoImage(image=img)
                    video_label.imgtk = imgtk
                    video_label.configure(image=imgtk)
                after_id = video_win.after(1, update_video_frame)
            except (ConnectionError, OSError) as e:
                if running:
                    status_label.config(text=f"❌ {str(e)}", fg="#E74C3C")
                    root.after(2000, close_video_chat)
            except Exception as e:
                if running:
                    status_label.config(text=f"❌ Error: {str(e)}", fg="#E74C3C")
                    root.after(2000, close_video_chat)

        def receive_audio():
            nonlocal audio_sock, audio_stream, running
            try:
                while running and audio_sock and audio_stream:
                    size_bytes = audio_sock.recv(4)
                    if not size_bytes:
                        break
                    chunk_size = struct.unpack('!I', size_bytes)[0]
                    if chunk_size > 65536:
                        print("Invalid audio chunk size")
                        break
                    data = bytearray()
                    while len(data) < chunk_size:
                        packet = audio_sock.recv(min(4096, chunk_size - len(data)))
                        if not packet:
                            break
                        data.extend(packet)
                    if len(data) == chunk_size:
                        audio_stream.write(bytes(data))
            except Exception as e:
                print(f"Audio receive error: {e}")
            finally:
                print("Audio receiver exiting")

        def send_video_stream():
            nonlocal sock, cap, video_label, running
            try:
                while running and cap.isOpened() and sock:
                    ret, frame = cap.read()
                    if not ret:
                        print("⚠️ Failed to read frame from camera")
                        break
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    img = Image.fromarray(frame_rgb)
                    img_width, img_height = img.size
                    ratio = min(video_frame.winfo_width()/img_width, video_frame.winfo_height()/img_height)
                    new_size = (int(img_width*ratio), int(img_height*ratio))
                    img = img.resize(new_size, Image.Resampling.LANCZOS)
                    imgtk = ImageTk.PhotoImage(image=img)
                    video_label.imgtk = imgtk
                    video_label.configure(image=imgtk)
                    frame = cv2.resize(frame, (640, 480))
                    _, encoded = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                    data = encoded.tobytes()
                    try:
                        sock.sendall(struct.pack('!I', len(data)) + data)
                    except (ConnectionError, BrokenPipeError):
                        break
                    time.sleep(0.033)
            except Exception as e:
                print(f"Video send error: {e}")
            finally:
                if cap and cap.isOpened():
                    cap.release()

        def send_audio_stream():
            nonlocal audio_sock, running
            try:
                FORMAT = pyaudio.paInt16
                CHANNELS = 1
                RATE = 44100
                CHUNK = 1024
                input_stream = pyaudio_instance.open(
                    format=FORMAT,
                    channels=CHANNELS,
                    rate=RATE,
                    input=True,
                    frames_per_buffer=CHUNK
                )
                while running and audio_sock:
                    try:
                        data = input_stream.read(CHUNK, exception_on_overflow=False)
                        audio_sock.sendall(struct.pack('!I', len(data)) + data)
                    except (ConnectionError, BrokenPipeError):
                        break
                    except Exception as e:
                        print(f"Audio send error: {e}")
                        break
                input_stream.stop_stream()
                input_stream.close()
            except Exception as e:
                print(f"Audio sender error: {e}")
            finally:
                print("Audio sender exiting")

        threading.Thread(target=send_video_stream, daemon=True).start()
        threading.Thread(target=send_audio_stream, daemon=True).start()
        threading.Thread(target=receive_audio, daemon=True).start()
        update_video_frame()

    except Exception as e:
        messagebox.showerror("Error", f"Video chat failed: {str(e)}")
        if video_win:
            video_win.destroy()
        root._video_chat_active = False

if __name__ == "__main__":
    show_login_page()
