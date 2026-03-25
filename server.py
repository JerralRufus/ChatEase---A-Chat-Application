import socket
import threading
import mysql.connector
import bcrypt
import random
import smtplib
from email.mime.text import MIMEText
import time
import traceback
import os
import pyaudio
import struct
from dotenv import load_dotenv

load_dotenv()

EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
DB_PASSWORD = os.getenv("DB_PASSWORD")

HOST = 'localhost'
PORT = 8000

db_config = {
    'user': 'root',
    'password': DB_PASSWORD,
    'host': 'localhost',
    'database': 'chat_app'
}

otp_storage = {}
rooms = {}

def get_db_connection():
    try:
        return mysql.connector.connect(**db_config)
    except Exception as e:
        print(f"Failed to connect to MySQL: {e}")
        traceback.print_exc()
        raise

def send_otp_email(to_email, otp):
    print(f"Attempting to send OTP {otp} to {to_email}")
    try:
        msg = MIMEText(f"Your OTP is: {otp}")
        msg['Subject'] = 'Chat App OTP Verification'
        msg['From'] = EMAIL_ADDRESS
        msg['To'] = to_email
        with smtplib.SMTP('smtp.gmail.com', 587) as server:
            server.starttls()
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.send_message(msg)
        print(f"OTP {otp} sent to {to_email}")
    except Exception as e:
        print(f"Failed to send OTP email to {to_email}: {e}")
        traceback.print_exc()
        raise

def store_otp(username, email, password, otp):
    otp_storage[(username, email)] = {
        'password': password,
        'otp': otp,
        'timestamp': time.time()
    }
    print(f"Stored OTP {otp} for {username}, {email}")

def request_otp(username, email, password):
    print(f"Processing OTP request for username: {username}, email: {email}")
    try:
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM users WHERE username = %s OR email = %s", (username, email))
        if cursor.fetchone():
            cursor.close()
            db.close()
            response = "ERROR|Username or email already exists"
            print(f"Response: {response}")
            return response
        cursor.close()
        db.close()
        otp = ''.join(random.choices('0123456789', k=6))
        try:
            send_otp_email(email, otp)
        except Exception as e:
            response = f"ERROR|Failed to send OTP email: {str(e)}"
            print(f"Response: {response}")
            return response
        store_otp(username, email, password, otp)
        response = "SUCCESS|OTP sent"
        print(f"Response: {response}")
        return response
    except Exception as e:
        response = f"ERROR|Failed to request OTP: {str(e)}"
        print(f"Response: {response}")
        return response

def register_user(username, email, password, otp):
    print(f"Verifying OTP for username: {username}, email: {email}, otp: {otp}")
    try:
        if (username, email) not in otp_storage:
            response = "ERROR|No OTP request found"
            print(f"Response: {response}")
            return response
        stored = otp_storage[(username, email)]
        if stored['otp'] != otp:
            response = "ERROR|Invalid OTP"
            print(f"Response: {response}")
            return response
        if time.time() - stored['timestamp'] > 300:
            response = "ERROR|OTP expired"
            print(f"Response: {response}")
            return response
        hashed_password = bcrypt.hashpw(stored['password'].encode('utf-8'), bcrypt.gensalt())
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            (username, email, hashed_password)
        )
        db.commit()
        cursor.close()
        db.close()
        del otp_storage[(username, email)]
        response = "SUCCESS|Registration successful"
        print(f"Response: {response}")
        return response
    except Exception as e:
        response = f"ERROR|Failed to register: {str(e)}"
        print(f"Response: {response}")
        return response

def authenticate_user(username, password):
    print(f"Authenticating username: {username}")
    try:
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute("SELECT password FROM users WHERE username = %s", (username,))
        result = cursor.fetchone()
        cursor.close()
        db.close()
        if result:
            stored_password = result[0]
            if isinstance(stored_password, str):
                stored_password = stored_password.encode('utf-8')
            if bcrypt.checkpw(password.encode('utf-8'), stored_password):
                response = "SUCCESS|Login successful"
                print(f"Response: {response}")
                return response
            else:
                response = "ERROR|Invalid password"
                print(f"Response: {response}")
                return response
        else:
            response = "ERROR|Username not found"
            print(f"Response: {response}")
            return response
    except Exception as e:
        response = f"ERROR|Authentication failed: {str(e)}"
        print(f"Response: {response}")
        return response

def create_room(room_id, client_socket, username):
    print(f"Creating room: {room_id} for {username}")
    try:
        if room_id in rooms:
            return f"ERROR|Room {room_id} already exists"
        rooms[room_id] = [(client_socket, username)]
        return "SUCCESS|Room created"
    except Exception as e:
        print(f"Error creating room {room_id}: {e}")
        return f"ERROR|Failed to create room: {str(e)}"

def join_room(room_id, client_socket, username):
    print(f"Joining room: {room_id} for {username}")
    try:
        if room_id not in rooms:
            return f"ERROR|Room {room_id} does not exist"
        for rid, clients in rooms.items():
            if any(client[1] == username for client in clients):
                return f"ERROR|User {username} is already in room {rid}"
        rooms[room_id].append((client_socket, username))
        for sock, uname in rooms[room_id]:
            if uname != username:
                try:
                    sock.send(f"MESSAGE|{room_id}|{username} has joined the room".encode('utf-8'))
                except Exception as e:
                    print(f"Error notifying {uname} in room {room_id}: {e}")
        return "SUCCESS|Joined room"
    except Exception as e:
        print(f"Error joining room {room_id}: {e}")
        return f"ERROR|Failed to join room: {str(e)}"

def leave_room(room_id, username):
    print(f"User {username} leaving room: {room_id}")
    try:
        if room_id in rooms:
            rooms[room_id] = [(sock, uname) for sock, uname in rooms[room_id] if uname != username]
            if not rooms[room_id]:
                del rooms[room_id]
                print(f"Room {room_id} deleted (empty)")
        return "SUCCESS|Left room"
    except Exception as e:
        print(f"Error leaving room {room_id}: {e}")
        return f"ERROR|Failed to leave room: {str(e)}"

def broadcast_message(room_id, message, sender_username):
    print(f"Broadcasting message to room {room_id}: {message} from {sender_username}")
    if room_id not in rooms:
        print(f"Room {room_id} does not exist for broadcasting")
        return
    for client_socket, username in rooms[room_id][:]:
        if username != sender_username:
            try:
                client_socket.send(f"MESSAGE|{room_id}|{sender_username}: {message}".encode('utf-8'))
            except Exception as e:
                print(f"Error broadcasting to {username} in room {room_id}: {e}")
                rooms[room_id] = [(sock, uname) for sock, uname in rooms[room_id] if uname != username]
                if not rooms[room_id]:
                    del rooms[room_id]
                    print(f"Room {room_id} deleted (empty)")

def broadcast_file(room_id, filename, filesize, sender_username, sender_socket):
    print(f"Broadcasting file {filename} to room {room_id} from {sender_username}")
    if room_id not in rooms:
        return
    for client_socket, username in rooms[room_id][:]:
        if username != sender_username:
            try:
                client_socket.send(f"FILE|{room_id}|{filename}|{filesize}".encode('utf-8'))
                with open(f"temp_{filename}", 'rb') as f:
                    while True:
                        data = f.read(1024)
                        if not data:
                            break
                        client_socket.send(data)
            except Exception as e:
                print(f"Error broadcasting file to {username} in room {room_id}: {e}")
                rooms[room_id] = [(sock, uname) for sock, uname in rooms[room_id] if uname != username]
                if not rooms[room_id]:
                    del rooms[room_id]
                    print(f"Room {room_id} deleted (empty)")

def handle_client(client_socket, addr):
    print(f"New connection from {addr}")
    current_username = None
    current_room = None
    try:
        while True:
            try:
                data = client_socket.recv(1024).decode('utf-8')
                if not data:
                    print(f"Client {addr} disconnected (no data received), username: {current_username}, room: {current_room}")
                    break
                print(f"Received from {addr} (username: {current_username}, room: {current_room}): {data}")
                action, *params = data.split('|')
                response = None
                if action == "LOGIN":
                    if len(params) != 2:
                        response = "ERROR|Invalid LOGIN parameters"
                    else:
                        username, password = params
                        if password == "reconnect":
                            db = get_db_connection()
                            cursor = db.cursor()
                            cursor.execute("SELECT username FROM users WHERE username = %s", (username,))
                            if cursor.fetchone():
                                response = "SUCCESS|Reconnect successful"
                                current_username = username
                            else:
                                response = "ERROR|Username not found"
                            cursor.close()
                            db.close()
                        else:
                            response = authenticate_user(username, password)
                            if response.startswith("SUCCESS"):
                                current_username = username
                elif action == "REQUEST_OTP":
                    if len(params) != 3:
                        response = "ERROR|Invalid REQUEST_OTP parameters"
                    else:
                        username, email, password = params
                        response = request_otp(username, email, password)
                elif action == "REGISTER":
                    if len(params) != 4:
                        response = "ERROR|Invalid REGISTER parameters"
                    else:
                        username, email, password, otp = params
                        response = register_user(username, email, password, otp)
                        if response.startswith("SUCCESS"):
                            current_username = username
                elif action == "CREATE_ROOM":
                    if len(params) != 1:
                        response = "ERROR|Invalid CREATE_ROOM parameters"
                    else:
                        room_id = params[0]
                        if not current_username:
                            response = "ERROR|Not logged in"
                        else:
                            response = create_room(room_id, client_socket, current_username)
                            if response.startswith("SUCCESS"):
                                current_room = room_id
                elif action == "JOIN_ROOM":
                    if len(params) != 1:
                        response = "ERROR|Invalid JOIN_ROOM parameters"
                    else:
                        room_id = params[0]
                        if not current_username:
                            response = "ERROR|Not logged in"
                        else:
                            response = join_room(room_id, client_socket, current_username)
                            if response.startswith("SUCCESS"):
                                current_room = room_id
                elif action == "LEAVE_ROOM":
                    if len(params) != 1:
                        response = "ERROR|Invalid LEAVE_ROOM parameters"
                    else:
                        room_id = params[0]
                        if not current_username:
                            response = "ERROR|Not logged in"
                        else:
                            response = leave_room(room_id, current_username)
                            if response.startswith("SUCCESS"):
                                current_room = None
                elif action == "MESSAGE":
                    if len(params) < 2:
                        response = "ERROR|Invalid MESSAGE parameters"
                    else:
                        room_id, message = params[0], '|'.join(params[1:])
                        if not current_username:
                            response = "ERROR|Not logged in"
                        else:
                            broadcast_message(room_id, message, current_username)
                            response = "SUCCESS|Message sent"
                elif action == "FILE":
                    if len(params) != 3:
                        response = "ERROR|Invalid FILE parameters"
                    else:
                        room_id, filename, filesize = params
                        filesize = int(filesize)
                        if not current_username:
                            response = "ERROR|Not logged in"
                        else:
                            temp_file = f"temp_{filename}"
                            received = 0
                            with open(temp_file, 'wb') as f:
                                while received < filesize:
                                    data = client_socket.recv(min(1024, filesize - received))
                                    if not data:
                                        print(f"Incomplete file transfer for {filename} from {addr}")
                                        break
                                    received += len(data)
                                    f.write(data)
                            if received == filesize:
                                broadcast_file(room_id, filename, filesize, current_username, client_socket)
                                response = "SUCCESS|File sent"
                            else:
                                response = "ERROR|Incomplete file transfer"
                            try:
                                os.remove(temp_file)
                            except:
                                pass
                elif action == "PING":
                    response = "PONG"
                    print(f"Received PING from {addr} (username: {current_username}, room: {current_room}), sending PONG")
                else:
                    response = "ERROR|Unknown action"
                    print(f"Unknown action from {addr}: {action}")
                if response:
                    print(f"Sending response to {addr} (username: {current_username}, room: {current_room}): {response}")
                    client_socket.send(response.encode('utf-8'))
            except ConnectionResetError as e:
                print(f"Connection reset by client {addr}, username: {current_username}, room: {current_room}: {e}")
                break
            except ConnectionAbortedError as e:
                print(f"Connection aborted for client {addr}, username: {current_username}, room: {current_room}: {e}")
                break
            except Exception as e:
                print(f"Error processing request from {addr}, username: {current_username}, room: {current_room}: {e}")
                traceback.print_exc()
                response = f"ERROR|Server error: {str(e)}"
                try:
                    client_socket.send(response.encode('utf-8'))
                except:
                    print(f"Failed to send error response to {addr}: socket likely closed")
                break
    finally:
        if current_username:
            for room_id in list(rooms.keys()):
                rooms[room_id] = [(sock, uname) for sock, uname in rooms[room_id] if uname != username]
                if not rooms[room_id]:
                    del rooms[room_id]
                    print(f"Room {room_id} deleted (empty)")
        print(f"Closing socket for {addr}, username: {current_username}, room: {current_room}")
        try:
            client_socket.close()
        except Exception as e:
            print(f"Error closing socket for {addr}: {e}")
        print(f"Connection closed for {addr}")

def start_video_server():
    import struct
    import numpy as np
    import cv2

    VIDEO_HOST = '0.0.0.0'
    VIDEO_PORT = 9999
    clients = []
    clients_lock = threading.Lock()

    def handle_video_client(conn, addr):
        print(f"[VIDEO CONNECT] {addr} connected for video stream.")
        with clients_lock:
            clients.append(conn)
        try:
            while True:
                length_bytes = conn.recv(4)
                if not length_bytes:
                    print(f"[VIDEO DISCONNECT] {addr} disconnected (no length bytes)")
                    break
                length = struct.unpack('!I', length_bytes)[0]
                if length > 1000000:
                    print(f"[VIDEO ERROR] {addr} sent invalid frame length: {length}")
                    break
                data = bytearray()
                while len(data) < length:
                    packet = conn.recv(min(65536, length - len(data)))
                    if not packet:
                        print(f"[VIDEO DISCONNECT] {addr} disconnected during frame transfer")
                        break
                    data.extend(packet)
                if len(data) != length:
                    print(f"[VIDEO ERROR] {addr} incomplete frame (got {len(data)} of {length} bytes)")
                    break
                with clients_lock:
                    for client in clients[:]:
                        if client != conn:
                            try:
                                client.sendall(struct.pack('!I', len(data)) + data)
                            except Exception as e:
                                print(f"[VIDEO ERROR] Failed to send to client: {e}")
                                clients.remove(client)
                                try:
                                    client.close()
                                except:
                                    pass
        except Exception as e:
            print(f"[VIDEO ERROR] {addr} exception: {e}")
        finally:
            with clients_lock:
                if conn in clients:
                    clients.remove(conn)
            try:
                conn.close()
            except:
                pass
            print(f"[VIDEO DISCONNECT] {addr} disconnected")

    video_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    video_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    video_server.bind((VIDEO_HOST, VIDEO_PORT))
    video_server.listen(5)
    print(f"[VIDEO SERVER] Listening on {VIDEO_HOST}:{VIDEO_PORT}")

    while True:
        try:
            conn, addr = video_server.accept()
            thread = threading.Thread(target=handle_video_client, args=(conn, addr))
            thread.daemon = True
            thread.start()
        except Exception as e:
            print(f"[VIDEO SERVER ERROR] Accept failed: {e}")
            break

def start_audio_server():
    import struct
    import pyaudio

    AUDIO_HOST = '0.0.0.0'
    AUDIO_PORT = 10000
    audio_clients = []
    audio_clients_lock = threading.Lock()
    pyaudio_instance = pyaudio.PyAudio()

    def handle_audio_client(conn, addr):
        print(f"[AUDIO CONNECT] {addr} connected for audio stream.")
        with audio_clients_lock:
            audio_clients.append(conn)
        try:
            while True:
                size_bytes = conn.recv(4)
                if not size_bytes:
                    print(f"[AUDIO DISCONNECT] {addr} disconnected (no size bytes)")
                    break
                chunk_size = struct.unpack('!I', size_bytes)[0]
                if chunk_size > 65536:
                    print(f"[AUDIO ERROR] {addr} sent invalid chunk size: {chunk_size}")
                    break
                data = bytearray()
                while len(data) < chunk_size:
                    packet = conn.recv(min(4096, chunk_size - len(data)))
                    if not packet:
                        print(f"[AUDIO DISCONNECT] {addr} disconnected during audio transfer")
                        break
                    data.extend(packet)
                if len(data) != chunk_size:
                    print(f"[AUDIO ERROR] {addr} incomplete audio (got {len(data)} of {chunk_size} bytes)")
                    break
                with audio_clients_lock:
                    for client in audio_clients[:]:
                        if client != conn:
                            try:
                                client.sendall(struct.pack('!I', len(data)) + data)
                            except Exception as e:
                                print(f"[AUDIO ERROR] Failed to send to client: {e}")
                                audio_clients.remove(client)
                                try:
                                    client.close()
                                except:
                                    pass
        except Exception as e:
            print(f"[AUDIO ERROR] {addr} exception: {e}")
        finally:
            with audio_clients_lock:
                if conn in audio_clients:
                    audio_clients.remove(conn)
            try:
                conn.close()
            except:
                pass
            print(f"[AUDIO DISCONNECT] {addr} disconnected")

    audio_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    audio_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    audio_server.bind((AUDIO_HOST, AUDIO_PORT))
    audio_server.listen(5)
    print(f"[AUDIO SERVER] Listening on {AUDIO_HOST}:{AUDIO_PORT}")

    while True:
        try:
            conn, addr = audio_server.accept()
            thread = threading.Thread(target=handle_audio_client, args=(conn, addr))
            thread.daemon = True
            thread.start()
        except Exception as e:
            print(f"[AUDIO SERVER ERROR] Accept failed: {e}")
            break
    pyaudio_instance.terminate()

def main():
    threading.Thread(target=start_video_server, daemon=True).start()
    threading.Thread(target=start_audio_server, daemon=True).start()
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server_socket.bind((HOST, PORT))
        server_socket.listen(5)
        print(f"Server listening on {HOST}:{PORT}")
        while True:
            try:
                client_socket, addr = server_socket.accept()
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                client_thread = threading.Thread(target=handle_client, args=(client_socket, addr))
                client_thread.start()
            except Exception as e:
                print(f"Error accepting client connection: {e}")
                traceback.print_exc()
    except Exception as e:
        print(f"Server failed to start: {e}")
        traceback.print_exc()
    finally:
        server_socket.close()
        print("Server socket closed")

if __name__ == "__main__":
    main()
