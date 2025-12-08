from configparser import ConfigParser

config = ConfigParser()

config['argus_server'] = {
    'host': '192.168.152.38',
    'port': 51000
}

config['eye_image_server'] = {
    'host': '10.10.10.4',
    'port': 62800
}

config['Update'] = {
    'host': '',
    'port': ''
}

with open('C:/Users/EYETrack/Desktop/MOBI/argus_network_config.ini', 'w') as f:
    config.write(f)