import eventlet
eventlet.monkey_patch()

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO
from models import SensorData, init_db
from mqtt_client import start_mqtt,subscribe,emit_server_message,publish
import time

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")
session = init_db()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/history")
def history_page():
    return render_template("history.html")

@app.route('/control')
def control():
    return render_template('control.html')

@app.route("/api/latest")
def get_latest():
    if session:
        latest = session.query(SensorData).order_by(SensorData.timestamp.desc()).first()
        if latest:
            return jsonify({
                "temperature": latest.temperature,
                "humidity": latest.humidity,
                "pressure": latest.pressure,
                "co2": latest.co2,
                "timestamp": latest.timestamp.strftime("%Y-%m-%d %H:%M:%S")
            })
    return jsonify({})

@app.route("/api/last10")
def get_last10():
    if session:
        records = session.query(SensorData).order_by(SensorData.timestamp.desc()).limit(10).all()
        records = list(reversed(records))  # oldest first for charts
        return jsonify([
            {
                "temperature": r.temperature,
                "humidity": r.humidity,
                "pressure": r.pressure,
                "co2": r.co2,
                "timestamp": r.timestamp.strftime("%H:%M")
            } for r in records
        ])
    return jsonify({})

@app.route("/api/history")
def get_history():
    if session:
        # Fetch with optional filters
        query = session.query(SensorData).order_by(SensorData.timestamp.desc())

        param = request.args.get("param")
        if param in ["temperature", "humidity", "co2", "pressure"]:
            query = query.filter(getattr(SensorData, param).isnot(None))

        start_date = request.args.get("start")
        end_date   = request.args.get("end")
        if start_date and end_date:
            from datetime import datetime
            s = datetime.strptime(start_date, "%Y-%m-%d")
            e = datetime.strptime(end_date, "%Y-%m-%d")
            query = query.filter(SensorData.timestamp.between(s, e))

        data = query.limit(500).all()
        return jsonify([{
            "temperature": d.temperature,
            "humidity": d.humidity,
            "pressure": d.pressure,
            "co2": d.co2,
            "timestamp": d.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        } for d in data])
    return jsonify({})

@app.route('/send_command', methods=['POST'])
def send_command():
    data = request.get_json()
    message = data.get('message', None)
    if message is not None:
        publish("command/message",message)

    return jsonify({'message': message})

#eventlet.spawn(start_mqtt(socketio))
eventlet.spawn(lambda: start_mqtt(socketio))
eventlet.spawn(emit_server_message)
socketio.start_background_task(subscribe)
time.sleep(2)
print("MQTT started")

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=8000, debug=True,use_reloader=False)
