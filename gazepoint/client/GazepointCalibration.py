import socket
import time
import re
import argparse

# Commands to send to the Open Gaze API
requests = {'start': ['<GET ID="CALIBRATE_START" />\r\n', '<SET ID="CALIBRATE_START" STATE="1"/>\r\n'],
            'show': ['<GET ID="CALIBRATE_SHOW" />\r\n', '<SET ID="CALIBRATE_SHOW" STATE="1" />\r\n'],
            'timeout': ['<GET ID="CALIBRATE_TIMEOUT" />', '<SET ID="CALIBRATE_TIMEOUT" VALUE="2" />\r\n'],
            'delay': ['<GET ID="CALIBRATE_DELAY" />', '<SET ID="CALIBRATE_DELAY" VALUE="0.5" />\r\n'],
            'clear': ['<SET ID="CALIBRATE_CLEAR"/>\r\n'],
            'reset': '<SET ID="CALIBRATE_RESET"/>\r\n'}

nine_point = {
    'one': ['<SET ID="CALIBRATE_ADDPOINT" X="0.1" Y="0.1"/>\r\n'],
    'two': ['<SET ID="CALIBRATE_ADDPOINT" X="0.5" Y="0.1"/>\r\n'],
    'three': ['<SET ID="CALIBRATE_ADDPOINT" X="0.9" Y="0.1"/>\r\n'],
    'four': ['<SET ID="CALIBRATE_ADDPOINT" X="0.9" Y="0.5"/>\r\n'],
    'five': ['<SET ID="CALIBRATE_ADDPOINT" X="0.5" Y="0.5"/>\r\n'],
    'six': ['<SET ID="CALIBRATE_ADDPOINT" X="0.1" Y="0.5"/>\r\n'],
    'seven': ['<SET ID="CALIBRATE_ADDPOINT" X="0.1" Y="0.9"/>\r\n'],
    'eight': ['<SET ID="CALIBRATE_ADDPOINT" X="0.5" Y="0.9"/>\r\n'],
    'nine': ['<SET ID="CALIBRATE_ADDPOINT" X="0.9" Y="0.9"/>\r\n']
}

# Socket send
def send(sock, msg):
    if isinstance(msg, list):
        for msg_str in msg:
            msgb = msg_str.encode()
            print('Sending:', msgb, '\n')
            totalsent = 0
            while totalsent < len(msgb):
                sent = sock.send(msgb[totalsent:])
                if sent == 0:
                    raise RuntimeError("socket connection broken")
                totalsent = totalsent + sent
    else:
        msgb = msg.encode()
        print('Sending:', msgb, '\n')
        totalsent = 0
        while totalsent < len(msgb):
            sent = sock.send(msgb[totalsent:])
            if sent == 0:
                raise RuntimeError("socket connection broken")
            totalsent = totalsent + sent


# Socket receive
def receive(sock):
    msg = ''
    numbytes = 0
    t0 = time.time()
    while True:
        chunk = sock.recv(1)

        if (len(chunk) == 0):
            break
        msg = msg + (chunk.decode())
        if (msg.endswith('\r\n')):
            print('Received:',msg.encode())
            break

    return msg

def setup_calib():
    send(s, requests['clear'])
    msg = receive(s)

    for point, cmd in nine_point.items():
        send(s, cmd)
        msg = receive(s)
        print(f'Set point {point}')

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Setting up the number of calibration points")
    parser.add_argument('--calib_count', type=int, default = 9, help="Pass 5 or 9 as the desired number of calibration points")
    args = parser.parse_args()
    calib_count = int(args.calib_count)

    # Connect to Gazepoint Control
    HOST = '127.0.0.1'
    PORT = 4242
    ADDRESS = (HOST, PORT)
    base_cmd_list = ['timeout', 'delay', 'start', 'show']

    # Connect to Gazepoint API
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect(ADDRESS)

    print('Connected')

    '''
    # Send request to start streaming data
    numreq = len(requests)
    for i in range(numreq):
        send(s, requests[i])
        msg = receive(s)
    '''

    if calib_count == 5:
        send(s, requests['reset'])
        msg = receive(s)
    else:
        setup_calib()

    for cmd in base_cmd_list:
        send(s, requests[cmd])
        msg = receive(s)
    
    s.close()