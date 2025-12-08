
from configparser import ConfigParser
import requests
import json
import pandas as pd
import time
import subprocess
import os

filename = None
global_ID = None
global_Visit = None

argus_server = "://10.10.10.4:8888"

def argus_network_data(config_file):
	config = ConfigParser()
	config.read(config_file)

	default_ip = config["Default"]["ip_address"]
	default_port = config["Default"]["port"]
	
	update_ip = config["Update"]["ip_address"]
	update_port = config["Update"]["port"]
	
	if len(update_ip) > 0:
		ip = update_ip
	else:
		ip = default_ip
	
	if len(update_port) > 0:
		port = update_port
	else:
		port = default_port
	
	return ip, port

def show_eye_camera():
    send_message(f"true", "show_eye_img")
    time.sleep(1)
    # from eye_image_client import main
    # main(None)
    subprocess.Popen(['python', 'eye_image_client.py'])

def get_argus_resp(msg:str)->dict:
    msg_url = f"http{argus_server}/{msg}"
    resp = requests.get(msg_url)
    print(msg_url)
    if resp.status_code != 200:
        print(f"Error with message: {msg}\nstatus_code:{resp.status_code}")
        raise Exception(f"Error with message: {msg}\nstatus_code:{resp.status_code}")
    
    return(json.loads(resp.text))

def send_message(message, method):
    data = {'message': message}
    # try:
    response = requests.post(f'http{argus_server}/{method}', data=data)
    print("Server Response: ", response.text)
    return response.text
    # except requests.exceptions.RequestException as e:
    #     print("Error: ", e)
	
def connect(ID, Visit, Task, Run):
    global global_ID, global_Visit, filename
    global_ID = ID
    global_Visit = Visit
    argus_ip_add, argus_port_num = argus_network_data("/home/nkirs/Desktop/MOBI/Stimuli/argus_network_config.ini")
    send_message(f"{ID},{Visit},{Task},{Run},{argus_ip_add},{argus_port_num}", "message")
    filename = f"sub-{ID}_ses-{Visit}_task-{Task}_run-{Run}_eyetracking.csv"
    
def record_data():
    # start recording if not already
    resp = get_argus_resp("status")
    if resp["status"]["active"] is False:
        resp = get_argus_resp("start")
        print("Recording started")
    return

def stop_data():
    # start recording if not already
    resp = get_argus_resp("status")
    if resp["status"]["active"] is True:
        resp = get_argus_resp("stop")
        print("Recording stopped")
    return

def save_data():
    global global_ID, global_Visit, filename
    # stop recording and pull csv from server
    stop_data()
    resp = json.loads(send_message("get_data", "get_data"))
    df = pd.DataFrame(resp["data"])
    directory = f'/home/nkirs/Desktop/MOBI/Output/sub-{global_ID}/ses-{global_Visit}/raw/'
    if not os.path.exists(directory):
        os.makedirs(directory)
        
    filename = os.path.join(directory, filename)

    root, ext = os.path.splitext(filename)
    suffix = 1
        
    # Keep going if the filename exists
    while os.path.isfile(f"{root}_{suffix}{ext}"):
        suffix += 1
        filename = f"{root}_{suffix}{ext}"
        
    df.to_csv(filename, index=False)
    print(f"data saved to: {filename}")

