# 💬 ChatEase -- Real-Time Chat Application

A feature-rich **real-time chat application** with secure
authentication, OTP verification, multimedia messaging, and live
audio/video communication.

Built using **Python (Socket Programming + Tkinter GUI)** with MySQL
database integration.

------------------------------------------------------------------------

## 🚀 Features

### 🔐 Authentication & Security

-   User registration with **Email OTP verification**
-   Secure password storage using **bcrypt hashing**
-   Login & reconnect support
-   MySQL-backed user database

------------------------------------------------------------------------

### 💬 Messaging System

-   Real-time messaging using **TCP sockets**
-   Multi-user **chat rooms**
-   Join / Create / Leave rooms
-   Broadcast messages instantly across clients

------------------------------------------------------------------------

### 📁 File Sharing

-   Send and receive files (documents, audio, etc.)
-   Automatic file transfer handling
-   Stored locally on client side

------------------------------------------------------------------------

### 🎥 Live Video & Audio Chat

-   Real-time **video streaming** using OpenCV
-   Live **audio communication** using PyAudio
-   Multi-client streaming support

------------------------------------------------------------------------

### 🧠 Smart Features

-   🌐 **Text Translation** 
-   🎤 **Speech-to-Text**
-   🔊 **Text-to-Speech (TTS)**
-   🎵 Audio file sharing

------------------------------------------------------------------------

### 🖥️ GUI Interface

-   Built with **Tkinter**
-   Clean chat bubbles UI
-   Login, Register, OTP, Room selection screens
-   Scrollable chat interface

------------------------------------------------------------------------


## ⚙️ Technologies Used

-   Python
-   Socket Programming
-   Tkinter
-   MySQL
-   bcrypt
-   OpenCV
-   PyAudio
-   SpeechRecognition
-   gTTS
-   deep_translator

------------------------------------------------------------------------

## 🛠️ Setup Instructions

### Clone the Repository

git clone https://github.com/JerralRufus/ChatEase---A-Chat-Application.git

cd chatease

### Install Dependencies

pip install -r requirements.txt

### Setup MySQL Database

CREATE DATABASE chat_app;

CREATE TABLE users ( id INT AUTO_INCREMENT PRIMARY KEY, username
VARCHAR(255), email VARCHAR(255), password BLOB );

### Configure Email

Store your Gmail ID , App Password and Database Password inside .env file

### Run the Server

python server.py

### Run the Client

python client.py

------------------------------------------------------------------------

## 🔌 Ports Used

-   Chat Server: 8000
-   Video Server: 9999
-   Audio Server: 10000

