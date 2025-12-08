import socket
import sys
import json
import time
from pylsl import StreamInfo, StreamOutlet, local_clock, vectord

DEFAULT_HOST = ""
DEFAULT_PORT = 5555

SAMPLING_RATE = 1000
STREAM_NAME = 'MindLogger'
CONTENT_TYPE = 'live_event'
DEVICE_ID = 'ml-' + socket.gethostname()
DEFAULT_LOG_FILE_NAME = 'x.txt'
ALL_CHANNELS = ['x', 'y', 'line_number', 'time', 'error', 'correct_path', 'actual_path']

class MLServer:
    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT):
        self.host = host
        self.port = port
        self.server_socket = None
        self.client_connection = None
        self.logfile = None
        self.stream_info = None
        self.outlet = None
        self.initialize_stream(ALL_CHANNELS)

    def initialize_stream(self, channels):
        self.channel_count = len(channels)
        stream_info = StreamInfo(STREAM_NAME, CONTENT_TYPE, self.channel_count, SAMPLING_RATE, 'string', DEVICE_ID)
        ml_channels = stream_info.desc().append_child('channels')
        for channel in channels:
            ch = ml_channels.append_child('channel')
            ch.append_child_value('label', channel)
            ch.append_child_value('unit', 'string')
            ch.append_child_value('type', 'live_event')
        self.outlet = StreamOutlet(stream_info)
        self.stream_info = stream_info
        print('LSL Stream initialized with all possible channels.')

    def push_empty_event_to_outlet(self, event_time):
        values = ["0"] * (self.channel_count)
        self.outlet.push_sample(vectord(values), event_time, True)

    def setup_socket(self):
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.server_socket.bind((self.host, self.port))
            print('Socket bind complete')
        except Exception as e:
            print('Bind failed:', str(e))
            sys.exit()

    def listen(self):
        self.server_socket.listen(10)
        print('Listening for connections... On port:', self.port)
        try:
            self.client_connection, addr = self.server_socket.accept()
            self.client_connection.settimeout(1)
            print('Connected with', addr[0] + ':' + str(addr[1]))
        except Exception as e:
            print('Error accepting connection:', str(e))

    def open_log_file(self, filename=DEFAULT_LOG_FILE_NAME):
        try:
            self.logfile = open(filename, 'w')
        except Exception as e:
            print('Error opening log file:', str(e))

    def log_event(self, values):
        try:
            self.logfile.write(str(values) + '\n')
        except Exception as e:
            print('Error writing to log file:', str(e))
            
    def create_stream(self, fields):
        self.channel_count = len(fields)
        stream_info = StreamInfo(STREAM_NAME , CONTENT_TYPE, self.channel_count , SAMPLING_RATE, 'string', DEVICE_ID)
        ml_channels = stream_info.desc().append_child('channels')
        for index in fields.keys():
            ch = ml_channels.append_child('channel')
            ch.append_child_value('label', index)
            ch.append_child_value('unit', 'string')
            ch.append_child_value('type', 'live_event')
        outlet = StreamOutlet(stream_info)
        self.destroy_previous_stream()
        self.stream_info = stream_info
        self.outlet = outlet
        print('LSL Stream setup complete with channel count:', self.channel_count)

    def handle_streams(self, data):
        self.channel_count = len(data)
        if self.channel_count < 1:
            return
        self.create_stream(data)

    def destroy_previous_stream(self):
        try:
            if self.outlet is not None:
                del self.stream_info
                del self.outlet
        except Exception as e:
            print("An error occurred while destroying a stream:", str(e))

    def push_event(self, data, event_time):
        # Fill in missing channels with zeroes
        string_values = [str(data.get(channel, 0)) for channel in ALL_CHANNELS]
        print(string_values, 'pushing event')
        if len(string_values) > 0:
            try:
                self.outlet.push_sample(vectord(string_values), event_time, True)
            except Exception as e:
                print(str(e))
                self.handle_streams(data)

    def process_event(self, event, event_time):
        try:
            item = json.loads(event)
            data = item.get('data')
            if not data:
                return
            log_values = [data.get(k, 0) for k in ALL_CHANNELS]
            self.log_event(log_values)
            self.push_event(data, event_time)
        except json.decoder.JSONDecodeError:
            print('Decoding error')

    def receive_data(self):
        while True:
            event_time = local_clock()
            try:
                received_data = self.client_connection.recv(4096).decode('utf-8')
                if 'live_event' not in received_data or '$$$' not in received_data:
                    continue
                events = received_data.split('$$$')
                for event in events:
                    if not event.endswith('}'):
                        continue
                    self.process_event(event, event_time)
            except KeyboardInterrupt:
                self.close()
                break
            except socket.timeout:
                self.push_empty_event_to_outlet(event_time)
            except Exception as e:
                print("An error occurred during data reception:", str(e))
                break

    def start(self):
        self.setup_socket()
        self.open_log_file()
        self.listen()
        self.receive_data()

    def close(self):
        if self.server_socket:
            self.server_socket.close()
        if self.client_connection:
            self.client_connection.close()
        if self.logfile:
            self.logfile.close()

if __name__ == "__main__":
    ml_server = MLServer()
    try:
        ml_server.start()
    except Exception as e:
        print("An error occurred:", str(e))
    finally:
        ml_server.close()
