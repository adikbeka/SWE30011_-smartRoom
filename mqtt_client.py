import eventlet
eventlet.monkey_patch()

import json
import paho.mqtt.client as mqtt
from models import SensorData, init_db
from flask_socketio import SocketIO
from awscrt import io, http, auth,mqtt
from awsiot import mqtt_connection_builder
import logging
from pathlib import Path
import os
from eventlet.queue import Queue
import queue

logger = logging.getLogger(__name__)
session = init_db()
socketio = None   # This will be set from app.py
mqtt_connection = None

message_queue = queue.Queue()

MQTT_BROKER = "a18ew6cb598ozs-ats.iot.ap-south-1.amazonaws.com"  # Change to your broker
# Get the directory of the current script
BASE_DIR = Path(__file__).resolve().parent
#Construct paths relative to this directory
CERT_PATH = (BASE_DIR / "certs" / "certificate.pem.crt").as_posix()
KEY_PATH  = (BASE_DIR / "certs" / "private.pem.key").as_posix()
CA_PATH   = (BASE_DIR / "certs" / "AmazonRootCA1.pem").as_posix()


print(CERT_PATH)
# Callback when the connection successfully connects
def on_connection_success(connection, callback_data):
    print("Mqtt Connection Successful with return code: {} session present: {}".format(callback_data.return_code,
                                                                                  callback_data.session_present))
# Callback when a connection attempt fails
def on_connection_failure(connection, callback_data):
    print("Mqtt Connection failed with error code: {}".format(callback_data.error))

# Callback when a connection has been disconnected or shutdown successfully
def on_connection_closed(connection, callback_data):
    print("Mqtt Connection closed")

def on_connection_interrupted(connection, error, **kwargs):
    print(f"Connection interrupted: {error}")

def on_connection_resumed(connection, return_code, session_present, **kwargs):
    print(f"Connection resumed. Return code: {return_code}, Session present: {session_present}")

def on_message_received(topic, payload, dup, qos, retain, **kwargs):
    global socketio,message_queue
    try:
        print(f"Received message: {payload}")
        payload = payload.decode('utf-8')
        data = json.loads(str(payload))
        message_queue.put(data)

        if session:
            # Save to DB
            entry = SensorData(temperature=data["temp"],
                               humidity=data["hum"],
                               pressure=data["pres"],
                               co2=data["co2"])
            session.add(entry)
            session.commit()

    except Exception as e:
        print(f"Invalid Data! Error: {e}")

def start_mqtt(sio):
    global socketio,mqtt_connection
    try:
        print("MQTT Initializing")
        socketio = sio
        mqtt_connection = mqtt_connection_builder.mtls_from_path(
            endpoint=MQTT_BROKER,
            cert_filepath=str(CERT_PATH),
            pri_key_filepath=str(KEY_PATH),
            root_ca_path=str(CA_PATH),
            client_id="FLASKAPP1",
            clean_session=False,
            keep_alive_secs=30,
            on_connection_interrupted=on_connection_interrupted,
            on_connection_resumed=on_connection_resumed,
            on_connection_success=on_connection_success,
            on_connection_failure=on_connection_failure,
            on_connection_closed=on_connection_closed
        )

        print("Establishing Connection!")
        connect_future = (mqtt_connection.connect())
        print("Waiting connection!")

        connect_future.result()  # Wait for connection to be established
        print("Connected to AWS IoT Core!")

    except Exception as e:
        print(f"MQTT Failed to Connect! : {e}")

def subscribe():
    global mqtt_connection
    """Continuously check the queue and subscribe to new topics."""
    subscribe_future, _ = (mqtt_connection.subscribe(
        topic="sensors/#",
        qos=mqtt.QoS.AT_LEAST_ONCE,
        callback=on_message_received
    ))
    subscribe_future.result()
    print(f"MQTT Subscribe Success!")

def publish(topic,message):
    global mqtt_connection
    msg = json.dumps(message)
    print(f"Publishing to {topic}: {msg}")
    mqtt_connection.publish(
        topic=topic,
        payload=msg,
        qos=mqtt.QoS.AT_LEAST_ONCE
    )

def emit_server_message():
    global socketio,message_queue
    while True:
        eventlet.sleep(0.1)  # Prevent CPU from spinning
        try:
            data = message_queue.get_nowait()  # Non-blocking
            socketio.emit('new_data', data)

        except queue.Empty:
            pass  # No messages, continue looping

