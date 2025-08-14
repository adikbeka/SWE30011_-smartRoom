import serial
import json

ser = serial.Serial('/dev/ttyACM0', 9600)  # Or ttyUSB0 depending on your setup

while True:
    line = ser.readline().decode('utf-8').strip()
    try:
        data = json.loads(line)
        print("Received:", data)
    except json.JSONDecodeError:
        print("Invalid JSON:", line)
