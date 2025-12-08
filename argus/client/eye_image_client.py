import socket
import cv2
import struct
import numpy as np
from PIL import Image
import configparser
import time
import sys
import threading

# Retrieving Network Cred
config = configparser.ConfigParser()
config.read("/home/nkirs/Desktop/MOBI/Stimuli/argus_network_config.ini")

EYE_IMG_IP = config.get('eye_image_server', 'host')
EYE_IMG_PORT = int(config.get('eye_image_server', 'port'))

server_address = (EYE_IMG_IP, EYE_IMG_PORT)

reconnect_counter = 0
reconnect, recv, quit = False, False, False

def init_server():
    # Create a TCP/IP socket
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Try to connect to the server
    for i in range(5):  # Try 5 times
        try:
            client_socket.connect(server_address)
            break  # If the connection is successful, break out of the loop
        except socket.error as e:
            print(f"Attempt {i+1} to connect to the server failed. Retrying in 5 seconds.")
            time.sleep(5)  # Wait for 5 seconds before trying again
    else:
        print("Could not connect to the server after 5 attempts.")
        client_socket.close()
        exit(1)  # Exit the program with an error code

    return client_socket
    
def recv_message(client_socket):
    # Receive the message header
    header_bytes = client_socket.recv(8)
    if not header_bytes:
        return None, None
        
    message_type, message_len = struct.unpack('!4sI', header_bytes)
   
    message_data = client_socket.recv(message_len)

    message_type = message_type.decode('utf-8', 'replace')

    message_type = message_type.replace('\x00', '')   
   
    return message_type, message_data

def send_message(client_socket, message_type, message_data):
    # Pack the message type and length
    header = struct.pack('!4sI', message_type.encode('utf-8'), len(message_data))

    # send the header & message data
    client_socket.sendall(header)
    client_socket.sendall(message_data)

def recv_and_disp_img(client_socket):
    global quit, recv, reconnect
    while True:
        try:
            # Receive message and message type
            message_type, message_data = recv_message(client_socket)
        except Exception as e:
            print("An error occurred: ", e)
            # Try to reconnect is the QUIT command hasn't been sent
            if not quit:
                print('Attempting to reconnect')
                if reconnect_counter < 5:
                    time.sleep(1)
                    reconnect_to_server(client_socket)
            else:
                break

        # Check the type of message received
        if message_type == "IMG":
            # Convert the encoded image data to a numpy array
            img_array = np.frombuffer(message_data, dtype=np.uint8)
            
            # Decode the image array
            img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
            
            # Display the image using OpenCV (you can replace this with your preferred method)
            if img is not None:
                cv2.imshow('Video Stream', img)
                key = cv2.waitKey(50)
                
                if key != -1:
                    if key == 27:
                        quit = True
            else:
                print('Failed to decode image.')
                
        elif message_type == 'RECV':
            print('Message received from server')
            reconnect = False
            recv = True
            client_socket.close()
            cv2.destroyAllWindows()
            break

def main(client_socket):
    global reconnect, quit, recv, reconnect_counter
    reconnect_counter = 0
    reconnect, recv, quit = False, False, False

    if client_socket == None:
        client_socket = init_server()

    try:
        receive_thread = threading.Thread(target=recv_and_disp_img, args=(client_socket,))
        receive_thread.start()
        i = 0
        message = ''
        while True:
            time.sleep(0.05)
            try:
                if quit:
                    if recv:
                        receive_thread.join()
                        break
                    message = 'QUIT'
                    send_message(client_socket, message, b'')
                else:
                    message = 'TEST'
                    send_message(client_socket, message, b'')

                i += 1
            except Exception as e:
                if not reconnect:
                    print('An error occurred while attempting to send a message to the server.')
                    print('Attempting to reconnect')
                    if reconnect_counter < 5:
                        time.sleep(1)
                        reconnect_to_server(client_socket)

    except Exception as e:
        # Throw an exception if something goes wrong
        # This way you know what went wrong.
        if not reconnect:
            print("An error occurred: ", e)
            # Try to reconnect
            print('Attempting to reconnect')
            if reconnect_counter < 5:
                time.sleep(1)
                reconnect_to_server(client_socket)
    finally:
        # Clean up the connection and close the OpenCV window
        print('Closed')
        client_socket.close()
        cv2.destroyAllWindows()
        reconnect = False

def reconnect_to_server(client_socket):
    global reconnect_counter, reconnect
    client_socket.close()
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    reconnect = False
    for i in range(5):  # Try 5 times
        try:
            client_socket.connect(server_address)
            print('Successfully reconnected')
            reconnect = True
            reconnect_counter += 1
            break  # If the connection is successful, break out of the loop
        except socket.error as e:
            print(f"Attempt {i+1} to reconnect to the server failed. Retrying in 5 seconds.")
            time.sleep(5)  # Wait for 5 seconds before trying again
    else:
        print("Could not reconnect to the server after 5 attempts.")
        client_socket.close()
        exit(1)  # Exit the program with an error code
    if reconnect:
        main(client_socket)
       
if __name__ == '__main__':
    main(None)
