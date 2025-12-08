import requests
import subprocess
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, jsonify

def run_gazepoint():
    gazepoint_path = r"C:\Program Files (x86)\Gazepoint\Gazepoint\bin64\Gazepoint.exe"
    subprocess.Popen([gazepoint_path])

def run_gazepoint_calibration():
    subprocess.run(['python', r"C:\Users\AP-CNL\Desktop\AP-CNL\GazepointCalibration.py"])

def run_five_point_calibration():
    subprocess.run(['python', r"C:\Users\AP-CNL\Desktop\AP-CNL\GazepointCalibration.py", "--calib_count", "5"])

def run_lsl_gazepoint():
    subprocess.Popen(['python', r"C:\Users\AP-CNL\Desktop\AP-CNL\LSLGazepoint.py"])

def handle_calibration_request():
    try:
        with ThreadPoolExecutor() as executor:
            executor.submit(run_gazepoint_calibration)
    except Exception as e:
        print(f"Error during calibration: {e}")

def handle_five_calibration_request():
    try:
        with ThreadPoolExecutor() as executor:
            executor.submit(run_five_point_calibration)
    except Exception as e:
        print(f"Error during calibration: {e}")

def start_gazepoint():
    try:
        run_gazepoint()
        return True
    except Exception as e:
        print(f"Error starting Gazepoint: {e}")
        return False

if __name__ == '__main__':
    app = Flask(__name__)
    
    @app.route('/start_gazepoint', methods=['GET'])
    def start_gazepoint_endpoint():
        success = start_gazepoint()
        return jsonify({'success': success})
    
    @app.route('/start_calibration', methods=['GET'])
    def start_calibration_endpoint():
        handle_calibration_request()
        return jsonify({'message': 'Calibration started'})
    
    @app.route('/start_five_calibration', methods=['GET'])
    def start_five_calibration_endpoint():
        handle_five_calibration_request()
        return jsonify({'message': 'Calibration started'})
    
    @app.route('/start_lsl', methods=['GET'])
    def start_lsl_endpoint():
        run_lsl_gazepoint()
        return jsonify({'message': 'LSL started'})
    
    app.run(host='0.0.0.0', port=5001)
