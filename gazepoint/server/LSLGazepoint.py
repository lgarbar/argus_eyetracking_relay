######################################################################################
# LSLGazepoint.py - LSL interface
# Written in 2019 by Gazepoint www.gazept.com
#
# To the extent possible under law, the author(s) have dedicated all copyright
# and related and neighboring rights to this software to the public domain worldwide.
# This software is distributed without any warranty.
#
# You should have received a copy of the CC0 Public Domain Dedication along with this
# software. If not, see <http://creativecommons.org/publicdomain/zero/1.0/>.
######################################################################################

# This Python script uses the Open Gaze API to communicate with the Gazepoint Control
# application. Eye gaze data is read via the Open Gaze API, and then streamed to LSL.

import argparse
import csv
import json
import socket
import time
import re
import pylsl as lsl

# Commands to send to the Open Gaze API
requests = ['<SET ID="ENABLE_SEND_DATA" STATE="1"/>\r\n',
            '<SET ID="ENABLE_SEND_POG_FIX" STATE="1" />\r\n',
            '<SET ID="ENABLE_SEND_POG_RIGHT" STATE="1" />\r\n',
            '<SET ID="ENABLE_SEND_PUPILMM" STATE="1" />\r\n']

# Socket send
def send(sock, msg):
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
            # print('Received:',msg.encode())
            break

    return msg

# Existing code for requests, send, receive functions...

if __name__ == "__main__":
    # Argument parsing
    parser = argparse.ArgumentParser(description="Stream data from Gazepoint and optionally save to a file.")
    parser.add_argument('--filename', type=str, help="File to save the raw data (e.g., data.json, data.csv).")
    args = parser.parse_args()

    # Connect to Gazepoint Control
    s = socket.socket()
    s.connect(('127.0.0.1', 4242))

    print('Connected')

    # Send request to start streaming data
    numreq = len(requests)
    for i in range(numreq):
        send(s, requests[i])
        msg = receive(s)

    # Determine serial number
    sn = "000000000"
    send(s, '<GET ID="SERIAL_ID" />\r\n')
    msg = receive(s)
    m = re.search('(?<=<ACK ID="SERIAL_ID" VALUE=")\d*\.\d+|\d+(?=" />)', msg)
    if m is not None:
        sn = m.group(0)
    print("Gazepoint device SN: ", 'gazepoint' + sn)
    
    # Initialize LSL entry
    info_gaze = lsl.StreamInfo('GazepointEyeTracker', 'gaze', 9, 60, 'float32', 'gazepoint' + sn)

    # Set meta-data for LSL entry
    info_gaze.desc().append_child_value("manufacturer", "Gazepoint")
    channels = info_gaze.desc().append_child("channels")
    channels.append_child("channel").append_child_value("label", "FPOGX") \
        .append_child_value("unit", "percent") \
        .append_child_value("type", "gaze")
    channels.append_child("channel").append_child_value("label", "FPOGY") \
        .append_child_value("unit", "percent") \
        .append_child_value("type", "gaze")
    channels.append_child("channel").append_child_value("label", "FPOGV") \
        .append_child_value("unit", "boolean") \
        .append_child_value("type", "gaze")
    channels.append_child("channel").append_child_value("label", "RPMM") \
        .append_child_value("unit", "float") \
        .append_child_value("type", "gaze")
    channels.append_child("channel").append_child_value("label", "RPMMV") \
        .append_child_value("unit", "boolean") \
        .append_child_value("type", "gaze")
    channels.append_child("channel").append_child_value("label", "RPOGX") \
        .append_child_value("unit", "percent") \
        .append_child_value("type", "gaze")
    channels.append_child("channel").append_child_value("label", "RPOGY") \
        .append_child_value("unit", "percent") \
        .append_child_value("type", "gaze")
    channels.append_child("channel").append_child_value("label", "RPOGV") \
        .append_child_value("unit", "boolean") \
        .append_child_value("type", "gaze")
    channels.append_child("channel").append_child_value("label", "TIME") \
        .append_child_value("unit", "float") \
        .append_child_value("type", "gaze")

    # Make an LSL outlet
    outlet_gaze = lsl.StreamOutlet(info_gaze)

    raw_data = {"FPOGX": [], "FPOGY": [], "FPOGV": [], "RPMM": [], "RPMMV": [], "RPOGX": [], "RPOGY": [], "RPOGV": [], "TIME": []}

    # Open file if filename is provided
    file = None
    if args.filename:
        if args.filename.endswith('.csv'):
            file = open(args.filename, 'w', newline='')
            csv_writer = csv.writer(file)
            # Write CSV header
            csv_writer.writerow(["FPOGX", "FPOGY", "FPOGV", "RPMM", "RPMMV", "RPOGX", "RPOGY", "RPOGV", "TIME"])
        elif args.filename.endswith('.json'):
            file = open(args.filename, 'w')
        else:
            print("Unsupported file format. Use .csv or .json")
            exit()

    # Continuously stream data and push each data sample to the LSL
    try:
        while True:
            # Receive data
            rxdat = s.recv(1024)
            data = bytes.decode(rxdat)

            # Parse data string
            FPOGX = None
            FPOGY = None
            FPOGV = None
            RPMM = None
            RPMMV = None
            RPOGX = None
            RPOGY = None
            RPOGV = None
            TIME = None

            # Split data string into a list of name="value" substrings
            datalist = data.split(" ")

            # Iterate through list of substrings to extract data values
            for el in datalist:
                if "FPOGX" in el and FPOGX is None:
                    FPOGX = float(el.split("\"")[1])
                if "FPOGY" in el and FPOGY is None:
                    FPOGY = float(el.split("\"")[1])
                if "FPOGV" in el and FPOGV is None:
                    FPOGV = float(el.split("\"")[1])
                if "RPOGX" in el and RPOGX is None:
                    RPOGX = float(el.split("\"")[1])
                if "RPOGY" in el and RPOGY is None:
                    RPOGY = float(el.split("\"")[1])
                if "RPOGV" in el and RPOGV is None:
                    RPOGV = float(el.split("\"")[1])
                if "RPMM" in el and RPMM is None:
                    RPMM = float(el.split("\"")[1])
                if "RPMMV" in el and RPMMV is None:
                    RPMMV = float(el.split("\"")[1])
                TIME = int(time.time() * 100000)

            # Save results
            raw_data["FPOGX"].append(FPOGX)
            raw_data["FPOGY"].append(FPOGY)
            raw_data["FPOGV"].append(FPOGV)
            raw_data["RPMM"].append(RPMM)
            raw_data["RPMMV"].append(RPMMV)
            raw_data["RPOGX"].append(RPOGX)
            raw_data["RPOGY"].append(RPOGY)
            raw_data["RPOGV"].append(RPOGV)
            raw_data["TIME"].append(TIME)
            
            # Push data to LSL
            samplegaze = [FPOGX, FPOGY, FPOGV, RPMM, RPMMV, RPOGX, RPOGY, RPOGV, TIME]
            samplegaze = [0 if el is None else el for el in samplegaze]
            outlet_gaze.push_sample(samplegaze)

            # Write raw data to file if filename is provided
            if file:
                if args.filename.endswith('.csv'):
                    csv_writer.writerow(samplegaze)
                elif args.filename.endswith('.json'):
                    # Convert raw_data to JSON and write to file
                    file.write(json.dumps(raw_data) + '\n')
                    raw_data = {"FPOGX": [], "FPOGY": [], "FPOGV": [], "RPMM": [], "RPMMV": [], "RPOGX": [], "RPOGY": [], "RPOGV": [], "TIME": []}

    except KeyboardInterrupt:
        print("Stream interrupted by user.")
    finally:
        if file:
            file.close()
        s.close()


