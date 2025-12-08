from flask import Flask, jsonify
import subprocess
import threading

app = Flask(__name__)

if __name__ == '__main__':
    SERVER_IP = '10.10.10.2'
    print(f"Starting server on {SERVER_IP}:5000")
    app.run(host=SERVER_IP, port=5000)
