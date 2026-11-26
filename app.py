import os
import cv2
import time
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from flask import Flask, Response, jsonify, render_template
from ultralytics import YOLO

app = Flask(__name__)

DB_PATH = "vehicles.db"
CCTV_URL = os.getenv("CCTV_URL", "0")  # 0 = webcam untuk tes; ganti dengan URL CCTV
MODEL_PATH = os.getenv("YOLO_MODEL", "yolo11n.pt")
COUNT_LINE_RATIO = float(os.getenv("COUNT_LINE_RATIO", "0.55"))

# COCO class IDs: car=2, motorcycle=3, bus=5, truck=7
VEHICLE_CLASSES = {2: "Mobil", 3: "Motor", 5: "Bus", 7: "Truk"}
state_lock = threading.Lock()
state = {
    "connected": False,
    "message": "Menunggu worker kamera...",
    "frame": None,
    "session_counts": {"Mobil": 0, "Motor": 0, "Bus": 0, "Truk": 0},
    "fps": 0.0,
    "last_update": None,
}
worker_started = False


@contextmanager
def db_connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with db_connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS vehicle_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_type TEXT NOT NULL,
                track_id INTEGER,
                direction TEXT NOT NULL,
                counted_at TEXT NOT NULL
            )
        """)
        conn.commit()


def save_event(vehicle_type, track_id, direction):
    with db_connect() as conn:
        conn.execute(
            "INSERT INTO vehicle_events (vehicle_type, track_id, direction, counted_at) VALUES (?, ?, ?, ?)",
            (vehicle_type, int(track_id), direction, datetime.now().isoformat(timespec="seconds"))
        )
        conn.commit()


def get_stats():
    with db_connect() as conn:
        totals = {name: 0 for name in VEHICLE_CLASSES.values()}
        rows = conn.execute(
            "SELECT vehicle_type, COUNT(*) AS total FROM vehicle_events GROUP BY vehicle_type"
        ).fetchall()
        for row in rows:
            totals[row["vehicle_type"]] = row["total"]

        recent = conn.execute(
            "SELECT vehicle_type, direction, counted_at FROM vehicle_events ORDER BY id DESC LIMIT 10"
        ).fetchall()

    with state_lock:
        connected = state["connected"]
        message = state["message"]
        fps = round(state["fps"], 1)
        session_counts = dict(state["session_counts"])
        last_update = state["last_update"]

    return {
        "connected": connected,
        "message": message,
        "fps": fps,
        "totals": totals,
        "grand_total": sum(totals.values()),
        "session_counts": session_counts,
        "last_update": last_update,
        "recent": [dict(row) for row in recent],
    }


def camera_worker():
    """Membaca CCTV, menjalankan YOLO tracking, dan menyimpan peristiwa crossing."""
    try:
        model = YOLO(MODEL_PATH)
    except Exception as exc:
        with state_lock:
            state["message"] = f"Gagal memuat model AI: {exc}"
        return

    source = int(CCTV_URL) if CCTV_URL.isdigit() else CCTV_URL
    cap = None
    last_reconnect = 0
    previous_y = {}
    counted_ids = set()
    frame_counter = 0
    fps_started = time.time()
    fps_value = 0.0

    while True:
        if cap is None or not cap.isOpened():
            if time.time() - last_reconnect < 2:
                time.sleep(0.2)
                continue
            last_reconnect = time.time()
            cap = cv2.VideoCapture(source)
            # Buffer kecil membantu mengurangi keterlambatan pada beberapa stream.
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)
            if not cap.isOpened():
                with state_lock:
                    state["connected"] = False
                    state["message"] = "CCTV tidak tersambung. Periksa URL, jaringan, dan kredensial."
                cap.release()
                cap = None
                time.sleep(2)
                continue

        ok, frame = cap.read()
        if not ok or frame is None:
            with state_lock:
                state["connected"] = False
                state["message"] = "Stream terputus; mencoba menyambungkan kembali..."
            cap.release()
            cap = None
            time.sleep(1)
            continue

        height, width = frame.shape[:2]
        line_y = int(height * COUNT_LINE_RATIO)

        try:
            results = model.track(
                frame,
                persist=True,
                tracker="bytetrack.yaml",
                classes=list(VEHICLE_CLASSES.keys()),
                conf=0.35,
                imgsz=640,
                verbose=False
            )
        except Exception as exc:
            with state_lock:
                state["message"] = f"Kesalahan pemrosesan AI: {exc}"
            time.sleep(0.5)
            continue

        cv2.line(frame, (0, line_y), (width, line_y), (0, 255, 255), 2)
        cv2.putText(frame, "GARIS PENGHITUNG", (12, max(25, line_y - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

        for result in results:
            boxes = result.boxes
            if boxes is None or boxes.id is None:
                continue

            coords = boxes.xyxy.cpu().numpy()
            classes = boxes.cls.cpu().numpy().astype(int)
            ids = boxes.id.cpu().numpy().astype(int)

            for box, class_id, track_id in zip(coords, classes, ids):
                if class_id not in VEHICLE_CLASSES:
                    continue

                x1, y1, x2, y2 = map(int, box)
                center_x = (x1 + x2) // 2
                center_y = (y1 + y2) // 2
                vehicle_type = VEHICLE_CLASSES[class_id]

                if track_id in previous_y and track_id not in counted_ids:
                    old_y = previous_y[track_id]
                    crossed = (old_y < line_y <= center_y) or (old_y > line_y >= center_y)
                    if crossed:
                        direction = "Turun" if center_y > old_y else "Naik"
                        try:
                            save_event(vehicle_type, track_id, direction)
                        except sqlite3.Error as exc:
                            with state_lock:
                                state["message"] = f"Gagal menyimpan database: {exc}"
                        else:
                            counted_ids.add(track_id)
                            with state_lock:
                                state["session_counts"][vehicle_type] += 1

                previous_y[track_id] = center_y

                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 220, 0), 2)
                label = f"{vehicle_type} ID:{track_id}"
                cv2.putText(frame, label, (x1, max(22, y1 - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 220, 0), 2)
                cv2.circle(frame, (center_x, center_y), 4, (0, 0, 255), -1)

        # Informasi sesi di video
        with state_lock:
            session_snapshot = dict(state["session_counts"])
        overlay = f"Mobil {session_snapshot['Mobil']} | Motor {session_snapshot['Motor']} | Bus {session_snapshot['Bus']} | Truk {session_snapshot['Truk']}"
        cv2.rectangle(frame, (8, 8), (min(width - 8, 760), 42), (20, 20, 20), -1)
        cv2.putText(frame, overlay, (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (255, 255, 255), 2)

        frame_counter += 1
        elapsed = time.time() - fps_started
        if elapsed >= 2:
            fps_value = frame_counter / elapsed
            frame_counter = 0
            fps_started = time.time()

        ok_jpg, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if ok_jpg:
            with state_lock:
                state["frame"] = encoded.tobytes()
                state["connected"] = True
                state["message"] = "CCTV terhubung dan AI berjalan."
                state["fps"] = fps_value
                state["last_update"] = datetime.now().isoformat(timespec="seconds")


def start_worker_once():
    global worker_started
    if not worker_started:
        worker_started = True
        thread = threading.Thread(target=camera_worker, daemon=True)
        thread.start()


@app.route("/")
def index():
    start_worker_once()
    return render_template("index.html")


@app.route("/video_feed")
def video_feed():
    def generate():
        while True:
            with state_lock:
                frame = state["frame"]
            if frame:
                yield (b"--frame\r\n"
                       b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")
            else:
                time.sleep(0.2)
    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/stats")
def api_stats():
    return jsonify(get_stats())


@app.route("/api/recent")
def api_recent():
    return jsonify(get_stats()["recent"])


if __name__ == "__main__":
    init_db()
    start_worker_once()
    # debug=False mencegah Flask reloader menjalankan worker kamera dua kali.
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
