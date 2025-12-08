from configparser import ConfigParser

config = ConfigParser()

config['Default'] = {
	"ip_address": "192.168.152.38",
	"port": "51000"
}
config['eye_image_server'] = {
	'host': '10.10.10.4', 
	'port': '62800'
}

with open("/home/nkirs/Desktop/MOBI/Stimuli/argus_network_config.ini", "w") as f:
    config.write(f)
