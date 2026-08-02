# LAN-Based Student Information System

## Project Overview
This project is a LAN-Based Student Information System that operates in a local network (LAN) using a client-server architecture. In this setup, one laptop acts as the Server (Host Machine), and two or more laptops act as Client Machines.

## System Architecture
* The server laptop hosts the web application and stores all data in a central SQLite database.
* The server is connected to a network switch using an Ethernet cable (or Wi-Fi on the same LAN).
* The client laptops are also connected to the same network.
* All devices communicate within the same LAN network.

## Features
* **Centralized Data Storage**: Hosted on the server.
* **Role-Based Access Control**: Secure Admin access to manage records, read-only for clients.
* **Offline Operation**: Works entirely on the local network; no internet connection required.

## Installation and Setup (Server)

1. **Install Dependencies**:
   Ensure Python is installed, then install Flask:
   ```bash
   pip install -r requirements.txt
   ```

2. **Initialize Database**:
   Run the database initialization script to create the database schema and insert initial data:
   ```bash
   python init_db.py
   ```

3. **Run the Server**:
   Start the Flask application:
   ```bash
   python app.py
   ```
   *The server runs on `0.0.0.0:5000` to allow access from any device on the network.*

## Accessing from Client Machines

1. **Find Server IP**: On the server laptop, find its local IP address (e.g., via `ipconfig` on Windows or `ifconfig`/`ip a` on Linux/macOS).
2. **Connect**: On a client machine, open a web browser and navigate to `http://<SERVER_IP>:5000`.
3. **Usage**: Clients can view and search student records but cannot edit them.

## Admin Access

Only the host (server/admin machine) has permission to add, edit, or delete data.
To manage records, log in as the admin:
* **Username**: admin
* **Password**: password
