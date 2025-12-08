# ------------------------------------------------------------------------------
# Import
# ------------------------------------------------------------------------------
import subprocess
import sys, os
import msvcrt
import socket
import struct
import pandas as pd
import pylsl
from configparser import ConfigParser
import time
from flask import Flask, jsonify, request
import threading
# ------------------------------------------------------------------------------
# Initializing Participant and Network Global Variables
# ------------------------------------------------------------------------------
def argus_network_data(config_file):
	config = ConfigParser()
	config.read(config_file)

	default_ip = config["argus_server"]["host"]
	default_port = config["argus_server"]["port"]
	
	update_ip = config["Update"]["host"]
	update_port = config["Update"]["port"]
	
	if len(update_ip) > 0:
		ip = update_ip
	else:
		ip = default_ip
	
	if len(update_port) > 0:
		port = int(update_port)
	else:
		port = int(default_port)
	
	return ip, port

participant_data_sent = False
ID = None
Visit = None
Task = None
Run = None
HostIPAddr, HostPortNum = argus_network_data("argus_network_config.ini")
filename = None
output = []
relay_status = {'active': False, 'reactivated': True}
eye_img_status = {'active': False}
# ------------------------------------------------------------------------------
# Flask App
# ------------------------------------------------------------------------------
app = Flask(__name__)

@app.route('/message', methods=['GET', 'POST'])
def message():
    global ID, Visit, Task, Run, HostIPAddr, HostPortNum, filename
    if request.method == 'POST':
        # This should be the message sent by the stim computer that passes the participant data and argus networking info
        message = request.form['message']
        message = message.split(",")

        ID = message[0]
        Visit = message[1]
        Task = message[2]
        Run = message[3]
        raw_output_dir = f"C:/Users/EYETrack/Desktop/MOBI/Output/sub-{ID}/ses-{Visit}/raw/"

        if not os.path.exists(raw_output_dir):
            os.makedirs(raw_output_dir)

        filename = f'sub-{ID}_ses-{Visit}_task-{Task}_run-{Run}_eyetracking.csv'

        filename = os.path.join(raw_output_dir, filename)

        if os.path.isfile(filename):
            root, ext = os.path.splitext(filename)
            suffix = 1
            new_file_path = f"{root}_{suffix}{ext}"

            # Keep incrementing the suffix until a unique filename is found
            while os.path.isfile(new_file_path):
                suffix += 1
                new_file_path = f"{root}_{suffix}{ext}"

            # Rename the existing file
            os.rename(filename, new_file_path)

        HostIPAddr = message[4]
        HostPortNum = int(message[5])
        return "Message received successfully!"
    else:
        return 'This is the message endpoint. Send a POST request with your message.'

# ------------------------------------------------------------------------------
# Definitions
# ------------------------------------------------------------------------------
# Command
CMD_GET_VERSION = 0x0000
CMD_START_DATAFILE_RECORDING = 0x0001
CMD_STOP_DATAFILE_RECORDING = 0x0002
CMD_OPEN_DATAFILE = 0x0003
CMD_CLOSE_DATAFILE = 0x0004
CMD_SET_XDAT = 0x0005
CMD_SET_DATAFILE_NAME = 0x0006
CMD_SET_CONNECT_TYPE = 0x0007
CMD_START_SDATA_UDP = 0x0008
CMD_STOP_SDATA_UDP = 0x0009
CMD_START_SVIDEO_UDP = 0x000A
CMD_STOP_SVIDEO_UDP = 0x000B
CMD_START_RVIDEO_UDP = 0x000C
CMD_STOP_RVIDEO_UDP = 0x000D
CMD_START_SVFILE_RECORDING = 0x000E
CMD_STOP_SVFILE_RECORDING = 0x000F
CMD_OPEN_SVFILE = 0x0010
CMD_CLOSE_SVFILE = 0x0011
CMD_DISPLAY_TPS_FULLSCREEN = 0x0012
CMD_HIDE_TPS_FULLSCREEN = 0x0013
CMD_SET_TP_TOTALNUM = 0x0014
CMD_SHOW_TP = 0x0015
CMD_HIDE_TP = 0x0016
CMD_GET_TP_TOTALNUM = 0x0017
CMD_GET_TP_POS = 0x0018
CMD_GET_DATAITEM = 0x0019

# Message
CMD_DATA_MSG = 0x81
CMD_JPEG_MSG = 0x82

# Response bit for network command
CMD_MASK = 0x00ffffff
CMD_RSP_BIT = 0x80000000
CMD_RSP_ERR_BIT = 0x40000000

# Network Socket Type
SOCKET_TYPE_DEFAULT = 0
SOCKET_TYPE_SERVER = 1
SOCKET_TYPE_CMD_TCP = 2
SOCKET_TYPE_SDATA_TCP = 3
SOCKET_TYPE_SDATA_UDP = 4
SOCKET_TYPE_RDATA_TCP = 5
SOCKET_TYPE_RDATA_UDP = 6
SOCKET_TYPE_SVIDEO_TCP = 7
SOCKET_TYPE_SVIDEO_UDP = 8
SOCKET_TYPE_RVIDEO_TCP = 9
SOCKET_TYPE_RVIDEO_UDP = 10

# Message Argus Signature
MSG_ARGUS_SIGNATURE = 0x20414753  # " AGS"

# Message Buffer Size
MSG_BUFFER_SIZE = 256
MSG_HEADER_SIZE = 56

# TypeCode definition
TYPECODE_SByte = 5  # An signed 8-bit integral type, values between -128 and 127.
TYPECODE_Byte = 6  # An unsigned 8-bit integral type, values between 0 and 255.
TYPECODE_Int16 = 7  # An signed 16-bit integral type, values between -32768 and 32767.
TYPECODE_UInt16 = 8  # An unsigned 16-bit integral type, values between 0 and 65535.
TYPECODE_UInt32 = 10  # An unsigned 32-bit integral type, values between 0 and 4294967295.
TYPECODE_Single = 13  # A floating point type, values ranging from approximately 1.5 x 10 -45 to 3.4 x 10 38 with a precision of 7 digits.

# ------------------------------------------------------------------------------
# LSL code
# ------------------------------------------------------------------------------
"""
NOTES: 
    -IF SENDING STIM MARKERS: must add 'na' to the marker stream whenever not sending an actual marker
"""
def set_channels(labels):
    info = pylsl.StreamInfo('Argus_Eye_Tracker', 'Gaze', len(labels), 180, 'string', 'argus-' + socket.gethostname())
    label_channels = info.desc().append_child('channels')

    for label in labels:
        ch = label_channels.append_child('channel')
        ch.append_child_value('label', label)
        ch.append_child_value('unit', 'na')
        ch.append_child_value('type', 'Eyetracking')

    print('Successfully established an LSL outlet.')
    return pylsl.StreamOutlet(info)


def pushToStream(data, outlet):
    outlet.push_sample(pylsl.vectord(data), pylsl.local_clock(), True)

#------------------------------------------------------------------------------
# GetBufByte:   Get byte from Buffer at position BPos
#    Buf		-	Buffer array
#    BPos		-	The position of buffer to get byte value
#    Return     -	Byte Value
#------------------------------------------------------------------------------
def GetBufByte(Buf, BPos):
    VByte = Buf[BPos]
    return VByte


#------------------------------------------------------------------------------
# GetBufWord:   Get word from Buffer at position BPos
#    Buf		-	Buffer array
#    BPos		-	The position of buffer to get word value
#    Return     -	Word Value
#------------------------------------------------------------------------------
def GetBufWord(Buf, BPos):
    VWord = Buf[BPos] + Buf[BPos+1] * 256
    return VWord


#------------------------------------------------------------------------------
# GetBufDWord:  Get double word from Buffer at position BPos
#    Buf		-	Buffer array
#    BPos		-	The position of buffer to get double word value
#    Return     -	Double Word Value
#------------------------------------------------------------------------------
def GetBufDWord(Buf, BPos):
    VDWord = Buf[BPos] + (Buf[BPos+1] + (Buf[BPos+2] + Buf[BPos+3] * 256) * 256) * 256
    return VDWord


#------------------------------------------------------------------------------
# GetBufQWord:  Get quad word from Buffer at position BPos
#    Buf		-	Buffer array
#    BPos		-	The position of buffer to get quad word value
#    Return     -	Quad Word Value
#------------------------------------------------------------------------------
def GetBufQWord(Buf, BPos):
    VQWord = Buf[BPos] + (Buf[BPos+1] + (Buf[BPos+2] + (Buf[BPos+3] + (Buf[BPos+4] + (Buf[BPos+5] + (Buf[BPos+6] + Buf[BPos+7] * 256) * 256) * 256) * 256) * 256) * 256) * 256
    return VQWord


#------------------------------------------------------------------------------
# CalCheckSum:  Calculate Check Sum of Buffer
#    Buf		-	Buffer array
#    BufSize	-	Buffer Size
#    Return		-	Check sum of buffer
#------------------------------------------------------------------------------
def CalCheckSum(Buf, BufSize):
    # Initialize Check Sum    
    CheckSum = 0

	# Calculate Sum of Buffer
    for i in range(0, BufSize):
        CheckSum += Buf[i]

    # Calculate Check Sum in Byte
    CheckSum = (~CheckSum + 1) & 0xFF 

    # Return result
    return CheckSum


#------------------------------------------------------------------------------
# SendETCmd:    Send Command to Eye Tracker
#    CSocket    -   Command Socket connected to Eye Tracker
#    Cmd		-	Command
#    Arg		-	Command Argument
#    Return		-	True if succeeded, False if failed
#------------------------------------------------------------------------------
def SendETCmd(CSocket, Cmd, Arg):
    # Convert Command to byte array in little endian
    CmdArr = Cmd.to_bytes(4, "little")

    # Convert Argument to byte array in little endian
    ArgArr = Arg.to_bytes(4, "little")

    # Set up Command Structure, please check details with Argus Network Protocol
    CmdStruc = [0x53, 0x47, 0x41, 0x20, 20, 0, 0, 0, CmdArr[0], CmdArr[1], CmdArr[2], CmdArr[3], 0, 0, 0, 0, ArgArr[0], ArgArr[1], ArgArr[2], ArgArr[3]]

    # Calculate Check Sum of Command Structure
    CSum = CalCheckSum(bytearray(CmdStruc), 20)
    
    # Convert Check Sum to byte array
    CSumArr = CSum.to_bytes(4, "little")
    
    # Updat command structure checksum
    CmdStruc[12] = CSumArr[0]

    # Try to send command
    try:
        CSocket.send(bytearray(CmdStruc))
    except Exception as e:
        print(e)
        # Return False if failed
        return False

    # Return True if succeeded
    return True

#------------------------------------------------------------------------------
# ProcMsgDataItem:  Process Message Data Item Value
#    Buf		    -	Buffer array
#    iDIndex	    -	Data Item Index
#    iCheckState	-	Data Item CheckState
#    iFlagShift	    -	Data Item CheckState Flag
#    iTypeCode	    -	Data Item Type
#    Return		    -	True if Data Item is available, Fasle if not
#------------------------------------------------------------------------------
def ProcMsgDataItem(Buf, iDIndex, iCheckState, iFlagShift, iTypeCode):
    
    # Return Flag
    FlagRtn = False
    
    # Data Item Value
    Val = bytearray(1)

    # Check State to verify whether Data Item is available
    if (((iCheckState >> iFlagShift) & 1) > 0):

        # Set Return Flag to True if available
        FlagRtn = True

        # Check whether type is signed char
        if (iTypeCode == TYPECODE_SByte):
            ValArr = Buf[iDIndex:(iDIndex+1)]
            Val = struct.unpack('<b', ValArr)
            iDIndex += 1
        # Check whether type is unsigned char
        elif (iTypeCode == TYPECODE_Byte):
            ValArr = Buf[iDIndex:(iDIndex+1)]
            Val = struct.unpack('<B', ValArr)
            iDIndex += 1
        # Check whether type is signed word
        elif (iTypeCode == TYPECODE_Int16):
            ValArr = Buf[iDIndex:(iDIndex+2)]
            Val = struct.unpack('<h', ValArr)
            iDIndex += 2
        # Check whether type is unsigned word
        elif (iTypeCode == TYPECODE_UInt16):
            ValArr = Buf[iDIndex:(iDIndex+2)]
            Val = struct.unpack('<H', ValArr)
            iDIndex += 2
        # Check whether type is float
        elif (iTypeCode == TYPECODE_UInt32):
            ValArr = Buf[iDIndex:(iDIndex+4)]
            Val = struct.unpack('<I', ValArr)
            iDIndex += 4
        # Check whether type is float
        elif (iTypeCode == TYPECODE_Single):
            ValArr = Buf[iDIndex:(iDIndex+4)]
            Val = struct.unpack('<f', ValArr)
            iDIndex += 4
        # Other type not supported
        else:
            FlagRtn = False
    
    # Return result
    return FlagRtn, iDIndex, iFlagShift+1, Val

#------------------------------------------------------------------------------
# ProcMsgDataV0:    Process Eye Tracker Data (Network Protocol Version 0), and display data result
#    Buf		    -	Buffer array to process
#    Return		    -	Buffer array left for future processing
#------------------------------------------------------------------------------
def ProcMsgDataV0(Buf, timemarker):
    # Initialize
    DataMsgSize = 0
    CheckState = 0

	# Search Argus Signature and get message size
    for BIndex in range(0, len(Buf) - MSG_HEADER_SIZE):
        if (GetBufDWord(Buf, BIndex) == MSG_ARGUS_SIGNATURE) & (GetBufWord(Buf, BIndex + 8) == CMD_DATA_MSG):
            DataMsgSize = GetBufDWord(Buf, BIndex + 4)
            break

    # Check the result
    if (DataMsgSize > 0):
        # Make sure whole message is available
        if ((DataMsgSize + BIndex) <= len(Buf)):
            return_data = {}
            return_data['current_time'] = time.time()
            return_data["start_of_record"] = timemarker
            # Data Item Flag Shift
            FlagShift = 0

            # Frame Number
            DIndex = BIndex + 24
            # print(f"\nFrame Number: {GetBufDWord(Buf, DIndex)}")

            # Update Rate
            DIndex += 16
            # print(f"Update Rate: {GetBufDWord(Buf, DIndex)}")

            # Get Check State of each Data Item
            DIndex += 8
            CheckState = GetBufQWord(Buf, DIndex)

            # Get Check State of each Data Item
            DIndex += 8
            Val = 0
            FlagData = False

	        # Get "start_of_record"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Byte)

        	# Get "status"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Byte)

	        # Get "overtime_count"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)

	        # Get "mark_value"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Byte)
	        # Get "XDAT"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)
            if (FlagData):
                return_data["XDAT"] = '{:d}'.format(Val[0])
                # print(f"XDAT: " + '{:d}'.format(Val[0]))

	        # Get "CU_video_field_num"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)

	        # Get "pupil_pos_horz"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "pupil_pos_vert"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "pupil_diam"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["pupil_diam"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"pupil_diam: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "pupil_height"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["pupil_height"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"pupil_height: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "cr_pos_horz"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "cr_pos_vert"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
	        # Get "cr_diam"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "horz_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["horz_gaze_coord"] = '{:.1f}'.format(Val[0]*0.1)
                # print(f"horz_gaze_coord: " + '{:.1f}'.format(Val[0]*0.1))

	        # Get "vert_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["vert_gaze_coord"] = '{:.1f}'.format(Val[0]*0.1)
                # print(f"vert_gaze_coord: " + '{:.1f}'.format(Val[0]*0.1))

	        # Get "horz_gaze_offset"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "vert_gaze_offset"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "hdtrk_X"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_X"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_X: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_Y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_Y"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_Y: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_Z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_Z"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_Z: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_az"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_az"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_az: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_el"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_el"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_el: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_rl"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_rl"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_rl: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "ET3S_scene_number"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_SByte)
            if (FlagData):
                return_data["ET3S_scene_number"] = '{:d}'.format(Val[0])
                # print(f"ET3S_scene_number: " + '{:d}'.format(Val[0]))

	        # Get "ET3S_gaze_length"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["ET3S_gaze_length"] = '{:.1f}'.format(Val[0])
                # print(f"ET3S_gaze_length: " + '{:.1f}'.format(Val[0]))

	        # Get "ET3S_horz_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["ET3S_horz_gaze_coord"] = '{:.1f}'.format(Val[0])
                # print(f"ET3S_horz_gaze_coord: " + '{:.1f}'.format(Val[0]))

	        # Get "ET3S_vert_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["ET3S_vert_gaze_coord"] = '{:.1f}'.format(Val[0])
                # print(f"ET3S_vert_gaze_coord: " + '{:.1f}'.format(Val[0]))

	        # Get "eyeplot_x"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "eyeplot_y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "ET3S_eye_location_X"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "ET3S_eye_location_Y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "ET3S_eye_location_Z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
	        # Get "ET3S_gaze_dir_X"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "ET3S_gaze_dir_Y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "ET3S_gaze_dir_Z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_X"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_Y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_Z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_az"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_el"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_rl"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "vergence_angle"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "verg_gaze_coord_x"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "verg_gaze_coord_y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "verg_gaze_coord_z_left"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "verg_gaze_coord_z_right"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

            # Return Buffer Array that has not been processed
            return [Buf[(DataMsgSize + BIndex):], return_data]

        # Return Buffer Array if not the whole eye data message received
        return Buf[BIndex:]

    # Return empty array if there's no Argus Eye Data Message found
    return Buf[len(Buf):]


#------------------------------------------------------------------------------
# ProcMsgDataV1:    Process Eye Tracker Data (Network Protocol Version 1), and display data result
#    Buf		    -	Buffer array to process
#    Return		    -	Buffer array left for future processing
#------------------------------------------------------------------------------
def ProcMsgDataV1(Buf, timemarker):
    # Initialize
    DataMsgSize = 0
    CheckState = 0

	# Search Argus Signature and get message size
    for BIndex in range(0, len(Buf) - MSG_HEADER_SIZE):
        if (GetBufDWord(Buf, BIndex) == MSG_ARGUS_SIGNATURE) & (GetBufWord(Buf, BIndex + 8) == CMD_DATA_MSG):
            DataMsgSize = GetBufDWord(Buf, BIndex + 4)
            break

    # Check the result
    if (DataMsgSize > 0):
        # Make sure whole message is available
        if ((DataMsgSize + BIndex) <= len(Buf)):
            return_data = {}
            return_data['current_time'] = time.time()
            return_data["start_of_record"] = timemarker
            # Data Item Flag Shift
            FlagShift = 0

            # Frame Number
            DIndex = BIndex + 24
            # print(f"\nFrame Number: {GetBufDWord(Buf, DIndex)}")

            # Update Rate
            DIndex += 16
            # print(f"Update Rate: {GetBufDWord(Buf, DIndex)}")

            # Get Check State of each Data Item
            DIndex += 8
            CheckState = GetBufQWord(Buf, DIndex)

            # Get Check State of each Data Item
            DIndex += 8
            Val = 0
            FlagData = False

	        # Get "start_of_record"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Byte)

        	# Get "status"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Byte)

	        # Get "overtime_count"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)

	        # Get "mark_value"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Byte)

	        # Get "XDAT"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)
            if (FlagData):
                return_data["XDAT"] = '{:d}'.format(Val[0])
                # print(f"XDAT: " + '{:d}'.format(Val[0]))

	        # Get "CU_video_field_num"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)

	        # Get "pupil_pos_horz"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "pupil_pos_vert"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "pupil_diam"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)
                if (FlagDataR):
                    return_data["pupil_diam"] = '{:.2f}'.format(Val[0]*0.01) + '/{:.2f}'.format(ValR[0]*0.01)
                    # print(f"pupil_diam: " + '{:.2f}'.format(Val[0]*0.01) + '/{:.2f}'.format(ValR[0]*0.01))

	        # Get "pupil_height"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)
                if (FlagDataR):
                    return_data["pupil_height"] = '{:.2f}'.format(Val[0]*0.01) + '/{:.2f}'.format(ValR[0]*0.01)
                    # print(f"pupil_height: " + '{:.2f}'.format(Val[0]*0.01) + '/{:.2f}'.format(ValR[0]*0.01))

	        # Get "cr_pos_horz"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "cr_pos_vert"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "cr_diam"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "cr2_pos_horz"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "cr2_pos_vert"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "cr2_diam"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "horz_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["horz_gaze_coord"] = '{:.1f}'.format(Val[0]*0.1)
                # print(f"horz_gaze_coord: " + '{:.1f}'.format(Val[0]*0.1))

	        # Get "vert_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["vert_gaze_coord"] = '{:.1f}'.format(Val[0]*0.1)
                # print(f"vert_gaze_coord: " + '{:.1f}'.format(Val[0]*0.1))

	        # Get "horz_gaze_offset"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "vert_gaze_offset"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "vergence_angle"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "verg_gaze_coord_x"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "verg_gaze_coord_y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "verg_gaze_coord_z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)

	        # Get "hdtrk_X"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_X"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_X: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_Y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_Y"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_Y: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_Z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_Z"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_Z: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_az"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_az"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_az: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_el"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_el"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_el: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "hdtrk_rl"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                return_data["hdtrk_rl"] = '{:.2f}'.format(Val[0]*0.01)
                # print(f"hdtrk_rl: " + '{:.2f}'.format(Val[0]*0.01))

	        # Get "ET3S_scene_number"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_SByte)
            if (FlagData):
                return_data["ET3S_scene_number"] = '{:d}'.format(Val[0])
                # print(f"ET3S_scene_number: " + '{:d}'.format(Val[0]))

	        # Get "ET3S_gaze_length"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["ET3S_gaze_length"] = '{:.1f}'.format(Val[0])
                # print(f"ET3S_gaze_length: " + '{:.1f}'.format(Val[0]))

	        # Get "ET3S_horz_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["ET3S_horz_gaze_coord"] = '{:.1f}'.format(Val[0])
                # print(f"ET3S_horz_gaze_coord: " + '{:.1f}'.format(Val[0]))

	        # Get "ET3S_vert_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["ET3S_vert_gaze_coord"] = '{:.1f}'.format(Val[0])
                # print(f"ET3S_vert_gaze_coord: " + '{:.1f}'.format(Val[0]))

	        # Get "SSC_horz_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["SSC_horz_gaze_coord"] = '{:.1f}'.format(Val[0])
                # print(f"SSC_horz_gaze_coord: " + '{:.1f}'.format(Val[0]))

	        # Get "SSC_vert_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["SSC_vert_gaze_coord"] = '{:.1f}'.format(Val[0])
                # print(f"SSC_vert_gaze_coord: " + '{:.1f}'.format(Val[0]))

	        # Get "eye_location_x"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "eye_location_y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "eye_location_z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "gaze_dir_x"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "gaze_dir_y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "gaze_dir_z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Int16)

	        # Get "aux_sensor_X"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_Y"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_Z"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_az"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_el"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)

	        # Get "aux_sensor_rl"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Int16)
	        # Get "eyelid_upper_vert"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_UInt16)
                if (FlagDataR):
                    return_data["eyelid_upper_vert"] = '{:.1f}'.format(Val[0]) + '/{:.1f}'.format(ValR[0])
                    # print(f"eyelid_upper_vert: " + '{:.1f}'.format(Val[0]) + '/{:.1f}'.format(ValR[0]))

	        # Get "eyelid_lower_vert"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_UInt16)
                if (FlagDataR):
                    return_data["eyelid_lower_vert"] = '{:.1f}'.format(Val[0]) + '/{:.1f}'.format(ValR[0])
                    # print(f"eyelid_lower_vert: " + '{:.1f}'.format(Val[0]) + '/{:.1f}'.format(ValR[0]))

	        # Get "blink_confidence"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt16)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_UInt16)
                if (FlagDataR):
                    return_data["blink_confidence"] = '{:.1f}'.format(Val[0]) + '/{:.1f}'.format(ValR[0])
                    # print(f"blink_confidence: " + '{:.1f}'.format(Val[0]) + '/{:.1f}'.format(ValR[0]))

	        # Get "ellipse_angle"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                FlagDataR, DIndex, FlagShift, ValR = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift - 1, TYPECODE_Single)

	        # Get "Gaze_LAOI"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_UInt32)
            if (FlagData):
                return_data["Gaze_LAOI"] = '{:d}'.format(Val[0])
                # print(f"Gaze_LAOI: " + '{:d}'.format(Val[0]))

	        # Get "LAOI_horz_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["LAOI_horz_gaze_coord"] = '{:.1f}'.format(Val[0])
                # print(f"LAOI_horz_gaze_coord: " + '{:.1f}'.format(Val[0]))

	        # Get "LAOI_vert_gaze_coord"
            FlagData, DIndex, FlagShift, Val = ProcMsgDataItem(Buf, DIndex, CheckState, FlagShift, TYPECODE_Single)
            if (FlagData):
                return_data["LAOI_vert_gaze_coord"] = '{:.1f}'.format(Val[0])
                # print(f"LAOI_vert_gaze_coord: " + '{:.1f}'.format(Val[0]))

            # Return Buffer Array that has not been processed
            return [Buf[(DataMsgSize + BIndex):], return_data]

        # Return Buffer Array if not the whole eye data message received
        return Buf[BIndex:]

    # Return empty array if there's no Argus Eye Data Message found
    return Buf[len(Buf):]

def ProcMsgData(NetworkVersion, Buf, timemarker):
    if NetworkVersion > 0:
        return ProcMsgDataV1(Buf, timemarker)
    else:
        return ProcMsgDataV0(Buf, timemarker)

def connect_to_host(HostIPAddr, HostPortNum):
     # Create TCP socket to connect to host
    CmdSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Set TCP_NODELAY
    CmdSocket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    # Set time out to 10 seconds
    CmdSocket.settimeout(10.0)
    # Show message for starting
    print(f"Start to connect {HostIPAddr} at port {HostPortNum}...\n")
    # Initialize default Argus Network Version to Protocol Version 0
    NetworkVersion = 0
    # Initialize Network Connected Flag
    FlagConnected = True
    # Initialize Data Receive Buffer
    DataRcvBuf = bytearray()
    # Try to connect to Eye Tracker Host
    try:
        # Connect to host
        CmdSocket.connect((HostIPAddr, HostPortNum))
    # Failed
    except Exception as e:
        print(e)
        # Change Connection Flag to False if failed
        FlagConnected = False
    # Send command to get Argus Network Protocol Version if connected
    if (FlagConnected):
        FlagConnected = SendETCmd(CmdSocket, CMD_GET_VERSION, 0)
    # Try to get Network Protocol Version
    if (FlagConnected):
        try:
            # Receive response
            CmdRcvBuf = CmdSocket.recv(MSG_BUFFER_SIZE)

            # Make sure it's valid
            if (len(CmdRcvBuf) > 16):
                # Calculate Check Sum of response
                CSum = CalCheckSum(CmdRcvBuf, len(CmdRcvBuf))

                # Check whether it's Network Protocol Version
                if (CSum == 0) & (GetBufDWord(CmdRcvBuf, 0) == MSG_ARGUS_SIGNATURE) & (GetBufWord(CmdRcvBuf, 8) == CMD_GET_VERSION):
                    # Update Network Protocol Version
                    NetworkVersion = CmdRcvBuf[16]
        except Exception as e:
            print(e)
            # Use Network Protocol Version 0 if failed
            NetworkVersion = 0

    # Create TCP socket to receive data from host if connected
    if (FlagConnected):
        DataSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Send Command to Host to wait for "Send Data" TCP connection if connected
    if (FlagConnected):
        FlagConnected = SendETCmd(CmdSocket, CMD_SET_CONNECT_TYPE, SOCKET_TYPE_SDATA_TCP)

    # Build "Send Data" TCP connection if connected
    if (FlagConnected):
        try:
            # Connect Data Socket to Host to build "Send Data" TCP connection
            DataSocket.connect((HostIPAddr, HostPortNum))

            # Set Data Socket time out to 10ms if succeeded
            DataSocket.settimeout(0.01)
        except Exception as e:
            print(e)
            # Change Connection Flag to False if failed
            FlagConnected = False

    # Quit if failed to build the connection
    if (FlagConnected == False):
        # Show message
        # print(f"Failed to connect {HostIPAddr} at port {HostPortNum}!")
        # print("Please double check the IP Address and Port Number that Eye Tracker is listening!\n")
        
        # Quit
        sys.exit()
    return FlagConnected, CmdSocket, DataSocket, DataRcvBuf, NetworkVersion

stop_relay_flag = False
def receive_data(FlagConnected, DataSocket, DataRcvBuf, NetworkVersion):
    global output, stop_relay_flag
    first = True
    lsl_outlet = None
    timemarker = 0.0

    # Keep receiving eye data from host if connected
    while (FlagConnected):
        if not relay_status['active']:
            break
        # Quit if ESC Key is pressed
        if msvcrt.kbhit() and msvcrt.getch() == chr(27).encode():
            sys.exit()

        # Try to receive data frome host
        try:
            # Receive data
            RBuf = DataSocket.recv(MSG_BUFFER_SIZE - len(DataRcvBuf))
                
            # Check whether it lost connection
            if (len(RBuf) > 0):

                # Get data
                DataRcvBuf += RBuf

                # Make sure there're enough data to start processing
                if (len(DataRcvBuf) > MSG_HEADER_SIZE):
                    EyeTrackerData = ProcMsgData(NetworkVersion, DataRcvBuf, timemarker)
                    DataRcvBuf = EyeTrackerData[0]
                    argus_data = EyeTrackerData[1]
                    if not os.path.isfile(filename):
                        pd.DataFrame([argus_data]).to_csv(filename, index=False, header=True)
                    else:
                        pd.DataFrame([argus_data]).to_csv(filename, index=False, header=False, mode='a')
                    if first:
                        try:
                            lsl_outlet = set_channels(list(argus_data.keys()))
                        except Exception as e:
                            print(e)
                            print('Failed to establish LSL outlet.')
                        first = False
                    output.append(argus_data)
                    vals = list(argus_data.values())
                    pushToStream([str(x) for x in vals], lsl_outlet)
                    timemarker += 1/180
            else:
                # Set Flag to Not Connected if lost connection
                FlagConnected = False

        # Continue if Timeout
        except socket.timeout as e:
            pass
            # print(e)

        # Set Flag to Not Connected if failed
        except Exception as e: 
            print(e)
            FlagConnected = False

def main(HostIPAddr, HostPortNum):
    # Show message for starting
    print(f"Start to receive eye data from {HostIPAddr}... (Press ESC to quit!)\n")
    
    
    # Connect to the Eye Tracker
    FlagConnected, CmdSocket, DataSocket, DataRcvBuf, NetworkVersion = connect_to_host(HostIPAddr, HostPortNum)
    
    return FlagConnected, CmdSocket, DataSocket, DataRcvBuf, NetworkVersion, HostIPAddr, HostPortNum

def r_data(FlagConnected, CmdSocket, DataSocket, DataRcvBuf, NetworkVersion, HostIPAddr, HostPortNum):

    # Receives data from buffer and passes it to LSL
    # print("Recording data from eye tracker")
    receive_data(FlagConnected, DataSocket, DataRcvBuf, NetworkVersion)

    # Show message
    # print(f"Failed to receive data from {HostIPAddr} at port {HostPortNum}! Please double check the connection!")
        
    # # Quit
    # sys.exit()

def relay_loop():
    """
    This function simulates a relay loop that generates and stores data.
    The loop continues indefinitely, but only "generates" data when relay_status['active'] is True.
    """
    global HostIPAddr, HostPortNum, stop_relay_flag
    frame_count = 0
    while True:
        frame_count += 1
        if relay_status['active']:
            if relay_status['reactivated']:
                FlagConnected, CmdSocket, DataSocket, DataRcvBuf, NetworkVersion, HostIPAddr, HostPortNum = main(HostIPAddr, HostPortNum)
                relay_status['reactivated'] = False
            r_data(FlagConnected, CmdSocket, DataSocket, DataRcvBuf, NetworkVersion, HostIPAddr, HostPortNum)
        elif eye_img_status['active']:
            # from eye_image_server import host
            # host()
            # subprocess.Popen(['python', 'eye_image_server.py'])
            eye_img_status['active'] = False
        else:
            print(f"Relay stopped at frame: {frame_count}")
            time.sleep(1)

@app.route('/show_eye_img', methods=['GET', 'POST'])
def show_eye_img():
    print('entered method')
    if request.method == 'POST':
        print('received the post request')
        # This should be the message sent by the stim computer that passes the participant data and argus networking info
        message = request.form['message']
        if message == 'true':
            eye_img_status['active'] = True
        return 'Starting server to show eye image.'
    else:
        return 'This is the message endpoint. Send a POST request with your message.'

@app.route('/start', methods=['GET'])
def start_relay():
    """
    This function starts the relay loop by setting relay_status['active'] to True.
    """
    global stop_relay_flag, output
    stop_relay_flag = False
    relay_status['active'] = True
    relay_status['reactivated'] = True
    output = []
    return jsonify(status='Relay started'), 200

@app.route('/status', methods=['GET'])
def status():
    """
    This function just tells us if the relay loop is running or not.
    """
    return jsonify(status=relay_status), 200

@app.route('/stop', methods=['GET'])
def stop_relay():
    """
    This function stops the relay loop by setting relay_status['active'] to False.
    """
    global stop_relay_flag
    stop_relay_flag = True
    relay_status['active'] = False
    return jsonify(status='Relay stopped'), 200

@app.route('/get_data', methods=['GET', 'POST'])
def get_data():
    """
    This function stops the relay loop, converts the generated data to a DataFrame,
    writes the data to a CSV file, and returns the full data file as a JSON response.
    """
    global output
    if request.method == 'POST':
        relay_status['active'] = False
        dat = pd.DataFrame(output)
        return jsonify(data=dat.to_dict()), 200
    else:
        return 'This is the message endpoint. Send a POST request with your message.'

if __name__ == '__main__':
    # Start the relay loop in a separate thread
    # could be the argus object or function.
    relay_thread = threading.Thread(target=relay_loop)
    relay_thread.daemon = True
    relay_thread.start()
    
    # Start the Flask app
    app.run(host='10.10.10.4', port=8888)