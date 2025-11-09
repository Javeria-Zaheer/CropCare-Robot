import os
import socket, threading, time, binascii, math
from flask import Flask,session, render_template, request, redirect, url_for, Response, send_from_directory, jsonify
from datetime import datetime
from ultralytics import YOLO
from flask_cors import CORS
import cv2
from pymongo import MongoClient
import base64
from flask import Flask, render_template, request, jsonify, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
import os, threading, time, socket, binascii, math, base64

# -------------------- Flask Setup --------------------
app = Flask(__name__)
CORS(app)

app.secret_key = "droneApp"


# -------------------- Folders --------------------
UPLOAD_FOLDER = 'static/uploads'
PREDICTED_FOLDER = 'static/predicted'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PREDICTED_FOLDER, exist_ok=True)

# -------------------- YOLO Model --------------------
model = YOLO('best.pt')  # replace with your trained model

# -------------------- Camera for live stream --------------------
ESP32_URL = "http://192.168.1.11:81/stream"
# cap = cv2.VideoCapture(ESP32_URL)


latest_frame = None

# -------------------- MongoDB Setup --------------------
client = MongoClient("mongodb://127.0.0.1:27017/?directConnection=true")
db = client["cropcare_db"]
users_collection = db["users"] 
detections_collection = db["detections"]

# -------------------- Drone Setup --------------------
DRONE_IP = "192.168.4.153"
DRONE_PORT = 8090
BIND_SOURCE_PORT = 0
METER_TO_SECONDS_UP = 0.8
METER_TO_SECONDS_DOWN = 0.6

current_thread = None
stop_event = None

# -------------------- Packet Lists --------------------
start_hex_list = [
    "66 80 80 80 80 01 01 99",
    "66 80 80 80 80 00 00 99",
    "66 80 80 80 80 04 04 99",
]
stop_hex_list = [
    "66 80 80 80 80 01 01 99",
    "66 80 80 80 80 00 00 99",
    "66 80 80 80 80 04 04 99",
]

# --- Right packets ---
right_hex_list = [
    "66 80 80 87 80 01 06 99",
    "66 80 80 88 83 01 0a 99",
    "66 80 80 88 a6 01 2f 99",
    "66 80 80 80 c3 01 42 99",
    "66 80 80 80 f4 01 75 99",
    "66 80 80 8a fe 01 75 99",
    "66 80 80 8c fe 00 72 99",
    "66 80 80 8e fe 00 70 99",
]

# --- Left packets ---
left_hex_list = [
    "66 80 80 98 75 01 ec 99",
    "66 80 80 80 70 01 f1 99",
    "66 80 80 6b 6a 01 00 99",
    "66 80 80 2b 6b 01 41 99",
    "66 80 80 14 6a 01 7f 99",
    "66 80 80 00 6a 01 6b 99",
    "66 80 80 8c fe 00 72 99",
    "66 80 80 00 6a 01 6b 99",
    "66 80 80 f1 80 01 70 99",
    "66 80 80 ff 80 01 7e 99",
    "66 80 80 ff 80 00 7f 99",
]

# --- Up + Right packets ---
up_hex_list = [
    
    "66 80 80 65 76 01 12 99",
    "66 80 80 a8 80 01 29 99",
    "66 80 80 cb 80 01 4a 99",
    "66 80 80 f1 80 01 70 99",
    "66 80 80 ff 80 01 7e 99",
    "66 80 80 ff 80 00 7f 99",
    "66 80 80 ff 80 00 7f 99",
    "66 80 80 ff 80 00 7f 99",
    "66 80 80 ff 80 00 7f 99",
    "66 80 80 ff 80 00 7f 99",
    "66 80 80 ff 80 00 7f 99",
    "66 80 80 ff 80 00 7f 99",
    "66 80 80 ff 80 00 7f 99",
    "66 80 80 ff 80 00 7f 99",
]

# --- Up A packets ---
forward = [
   "66 80 87 80 80 00 07 99",
   "66 80 8c 80 80 00 0c 99",
   "66 80 95 80 80 00 15 99",
   "66 80 b2 80 80 00 32 99",
   "66 80 d2 80 80 00 52 99",
   "66 88 fc 80 80 00 74 99",
   "66 8a ff 80 80 00 75 99",
   "66 85 ff 80 80 00 7a 99",
   "66 81 ff 80 80 00 7e 99",
   "66 80 ff 80 80 00 7f 99",
]

# --- Up B packets ---
left= [
    "66 62 80 80 80 00 e2 99",
    "66 5f 80 80 80 00 df 99",
    "66 5d 80 80 80 00 dd 99",
    "66 36 8e 80 80 00 b8 99",
    "66 05 95 80 80 00 90 99",
    "66 01 8f 80 80 00 8e 99",
    "66 01 8d 80 80 00 8c 99",


]
down= [
    "66 80 80 58 85 00 dd 99",
    "66 80 80 36 80 00 b6 99",
    "66 80 80 0e 80 00 8e 99",
    "66 80 80 00 81 00 81 99",
    "66 80 80 00 80 00 80 99",
   


]
# --- Up C packets ---
backward = [
    "66 80 5d 80 80 01 dc 99",
    "66 80 1e 80 80 01 9f 99",
    "66 80 03 80 80 01 82 99",
    "66 80 03 80 80 00 83 99",
    "66 80 01 80 80 00 81 99",
    "66 80 01 80 80 00 81 99",

]
right = [
    "66 9b 95 80 80 01 0f 99",
    "66 a3 96 80 80 01 34 99",
    "66 bc 96 80 80 01 2b 99",
    "66 fd 80 80 80 01 7c 99",
    "66 fd 80 80 80 00 7d 99",
]
up_forward = [
    "66 98 55 96 80 00 db 99",
    "66 98 55 9a 80 00 d7 99",
    "66 98 55 9e 79 00 2a 99",
    "66 95 60 aa 78 00 27 99",
    "66 91 76 c2 73 00 56 99",
    "66 90 8f db 70 00 b4 99",
    "66 8f a3 f1 6d 00 b0 99",
    "66 8f bc fd 6a 00 a4 99",
    "66 92 d3 fd 6b 00 d7 99",
    "66 95 dc fd 6b 00 df 99",
    "66 96 e3 fd 6b 00 e3 99",
    "66 97 ec fd 6b 00 ed 99",
    "66 98 f2 fd 6b 00 fc 99",
    "66 9a f8 fd 6b 00 f4 99",
    "66 9a fb fd 6b 00 f7 99",
    "66 9b fc fd 6b 00 f1 99",
    "66 9c fb fd 6a 00 f0 99",
    "66 9f fb fd 6a 00 f3 99",
    "66 9e fb fd 6a 00 f2 99",
    "66 9c fb fd 6a 00 f0 99",
    "66 9b fc fd 6a 00 f0 99",
    "66 9a fc fd 6a 00 f1 99",
    "66 97 fc fd 6a 00 fc 99",
    "66 97 fc fd 69 00 ff 99",
    "66 97 fc fd 6a 00 fc 99",
]
right_backrward=[
   "66 95 6b 80 80 01 ff 99",
   "66 96 6c 80 80 01 fb 99",
   "66 9c 64 80 80 01 f9 99",
   "66 c8 25 80 80 01 ec 99",
   "66 d4 23 80 80 01 f6 99",
   "66 d8 26 80 80 01 ff 99",
   "66 d9 26 80 80 01 fe 99",
   "66 d9 27 80 80 01 ff 99",
   "66 d9 27 80 80 00 fe 99",
   "66 da 27 80 80 00 fd 99",
   "66 d9 27 80 80 00 fe 99",


]
left_backrward=[
    "66 79 80 80 80 01 f8 99",
    "66 73 79 80 80 01 0b 99",
    "66 64 6b 80 80 01 0e 99",
    "66 3a 44 80 80 01 7f 99",
    "66 23 2b 80 80 01 09 99",
    "66 24 2a 80 80 00 0e 99",
    "66 25 28 80 80 00 0d 99",
    "66 24 28 80 80 00 0c 99",
    "66 24 2a 80 80 00 0e 99",
    "66 23 2a 80 80 00 09 99",
    "66 24 2a 80 80 00 0e 99",
    "66 24 28 80 80 00 0c 99",
    "66 24 2a 80 80 00 0e 99",
    "66 24 28 80 80 00 0c 99",
    "66 25 28 80 80 00 0d 99",
    "66 25 27 80 80 00 02 99",
    "66 25 28 80 80 00 0d 99",
    "66 24 2a 80 80 00 0e 99",
    "66 23 2a 80 80 00 09 99",
    "66 24 2a 80 80 00 0e 99",
    "66 23 2b 80 80 00 08 99",


]

left_forward=[
    "66 56 9f 8080 00 c9 99",
    "66 54 a1 80 80 00 f5 99",
    "66 4d a6 80 80 00 eb 99",
    "66 39 bb 80 80 00 82 99",
    "66 1e d2 80 80 00 cc 99",
    "66 1d d1 80 80 00 cc 99",
    "66 1e d1 80 80 00 cf 99",
    "66 1e d2 80 80 00 cc 99",
    "66 1e d1 80 80 00 cf 99",


]
right_forward=[
    "66 96 bc 80 80 00 2a 99",
    "66 96 bf 80 80 00 29 99",
    "66 9e d0 80 80 00 4e 99",
    "66 b1 ef 80 80 00 5e 99",
    "66 b5 f3 80 80 00 46 99",
    "66 b9 f1 80 80 00 48 99",
    "66 bc f0 80 80 00 4c 99",
    "66 bd ef 80 80 00 52 99",
    "66 be ee 80 80 00 50 99",
    "66 bf ee 80 80 00 51 99",
    
]

treatments = {
    "yellowrust": {
      "en": {
        "disease": "Yellow Rust (also called Stripe Rust)",
        "causes": "It is caused by a fungus named Puccinia striiformis. This fungus grows well in cool and moist weather and spreads through wind and infected plant parts.",
        "effects": "Yellow rust makes yellow lines or stripes on the leaves. It reduces the plant’s ability to make food, causing weak plants and low crop yield. Severely infected plants may dry early.",
        "treatment": "Use rust-resistant wheat varieties. Spray fungicides like propiconazole or tebuconazole when the disease starts. Avoid growing the same crop every year and remove infected plants."
      },
      "ur": {
        "disease": "پیلا زنگ (جسے پٹی دار زنگ بھی کہا جاتا ہے)",
        "causes": "یہ بیماری ایک فنگس Puccinia striiformis کی وجہ سے ہوتی ہے۔ یہ ٹھنڈے اور نم موسم میں تیزی سے بڑھتی ہے اور ہوا کے ذریعے پھیلتی ہے۔",
        "effects": "پیلا زنگ گندم کے پتوں پر پیلی لکیریں بناتا ہے۔ اس سے پودا کمزور ہو جاتا ہے اور پیداوار کم ہو جاتی ہے۔",
        "treatment": "زنگ سے محفوظ اقسام کاشت کریں، propiconazole یا tebuconazole اسپرے کریں، فصل کی تبدیلی کریں اور متاثرہ پودے ہٹا دیں۔"
      }
    },

    "brownrust": {
      "en": {
        "disease": "Brown Rust",
        "causes": "Caused by the fungus Puccinia triticina. It thrives in warm and humid weather and spreads through windborne spores.",
        "effects": "Brown rust causes brown spots on leaves, reducing photosynthesis and yield.",
        "treatment": "Use resistant varieties and apply fungicides like propiconazole when symptoms appear."
      },
      "ur": {
        "disease": "بھورا زنگ",
        "causes": "یہ فنگس Puccinia triticina کی وجہ سے ہوتا ہے جو گرم اور مرطوب موسم میں پھیلتا ہے۔",
        "effects": "یہ بیماری پتوں پر بھورے دھبے بناتی ہے جس سے پودا کمزور ہو جاتا ہے۔",
        "treatment": "مزاحم اقسام کاشت کریں اور propiconazole جیسے فنگس کش اسپرے کریں۔"
      }
    },

    "septoria": {
      "en": {
        "disease": "Septoria Leaf Blotch",
        "causes": "It is caused by the fungus Septoria tritici. It spreads through rain splash and infected seeds.",
        "effects": "Causes brown or gray spots with yellow edges on leaves, reducing photosynthesis.",
        "treatment": "Use clean seeds, resistant varieties, and apply fungicides like tebuconazole."
      },
      "ur": {
        "disease": "سیپٹوریا پتہ دھبہ",
        "causes": "یہ فنگس Septoria tritici کی وجہ سے ہوتی ہے جو بارش کے چھینٹوں سے پھیلتی ہے۔",
        "effects": "یہ بیماری پتوں پر بھورے یا سرمئی دھبے بناتی ہے جن کے کنارے پیلے ہوتے ہیں۔",
        "treatment": "صاف بیج استعمال کریں، مزاحم اقسام کاشت کریں، اور tebuconazole اسپرے کریں۔"
      }
    },

    "mildew": {
      "en": {
        "disease": "Powdery Mildew",
        "causes": "Caused by the fungus Blumeria graminis. It spreads rapidly in dry and cool weather.",
        "effects": "White powder-like patches appear on leaves and stems, weakening the plant.",
        "treatment": "Use resistant varieties, avoid overcrowding, and spray sulfur-based fungicides."
      },
      "ur": {
        "disease": "پاؤڈری پھپھوندی",
        "causes": "یہ فنگس Blumeria graminis کی وجہ سے ہوتی ہے جو خشک اور ٹھنڈے موسم میں پھیلتی ہے۔",
        "effects": "پتوں پر سفید پاؤڈر کی طرح تہہ بن جاتی ہے جو پودے کو کمزور کر دیتی ہے۔",
        "treatment": "مزاحم اقسام لگائیں، پودوں کو زیادہ گنجان نہ رکھیں، اور سلفر اسپرے کریں۔"
      }
    },

    "healthy": {
      "en": {
        "disease": "Healthy Crop",
        "causes": "No disease detected.",
        "effects": "Your crop is in good condition.",
        "treatment": "Continue regular monitoring and apply balanced fertilizers."
      },
      "ur": {
        "disease": "صحت مند فصل",
        "causes": "کوئی بیماری نہیں پائی گئی۔",
        "effects": "آپ کی فصل اچھی حالت میں ہے۔",
        "treatment": "فصل کی نگرانی جاری رکھیں اور متوازن کھاد استعمال کریں۔"
      }
    }
  }



# -------------------- Helper Functions --------------------
def hex_to_bytes(h):
    return binascii.unhexlify("".join(h.split()))

def choose_packet_list(dx, dy, dz=0):
    abs_dx, abs_dy, abs_dz = abs(dx), abs(dy), abs(dz)
    if abs_dz > max(abs_dx, abs_dy):
        return up_hex_list if dz > 0 else down
    if abs_dx > 0.01 and abs_dy > 0.01:
        if dx > 0 and dy > 0: return right_forward
        if dx < 0 and dy > 0: return left_forward
        if dx > 0 and dy < 0: return right_backrward
        if dx < 0 and dy < 0: return left_backrward
    if abs_dx > abs_dy: return right if dx > 0 else left
    if abs_dy >= abs_dx: return forward if dy > 0 else backward
    return forward

def stream_packets(packet_list, stop_ev, delay=0.05):
    packets = [hex_to_bytes(h) for h in packet_list]
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if BIND_SOURCE_PORT:
        try: sock.bind(('', BIND_SOURCE_PORT))
        except: pass
    while not stop_ev.is_set():
        for p in packets:
            if stop_ev.is_set(): break
            try: sock.sendto(p, (DRONE_IP, DRONE_PORT))
            except: pass
            time.sleep(delay)
    sock.close()

def play_sequence(sequence, stop_ev):
    for packets, duration in sequence:
        if stop_ev.is_set(): break
        tstop = threading.Event()
        streamer = threading.Thread(target=stream_packets, args=(packets, tstop, 0.05))
        streamer.start()
        startt = time.time()
        while time.time() - startt < duration:
            if stop_ev.is_set(): break
            time.sleep(0.05)
        tstop.set()
        streamer.join()

latest_frame = None
annotated_frame = None

# --- Camera Thread ---
def camera_reader():
    global latest_frame
    while True:
        cap = cv2.VideoCapture(ESP32_URL)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not cap.isOpened():
            print("[WARN] Reconnecting to camera...")
            time.sleep(2)
            continue
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                print("[WARN] Lost frame, reconnecting...")
                cap.release()
                break
            latest_frame = cv2.resize(frame, (480, 360))
            time.sleep(0.005)


# --- YOLO Processing Thread ---

def yolo_processor(user_email):
    global latest_frame, annotated_frame
    while True:
        if latest_frame is not None:
            results = model.predict(latest_frame, conf=0.25, imgsz=320, verbose=False)
            for r in results:
                annotated_frame = r.plot()
                detections = []

                if r.boxes is not None and len(r.boxes) > 0:
                    for box in r.boxes:
                        cls_idx = int(box.cls[0])
                        conf_score = float(box.conf[0]) * 100
                        cls_name = model.names[cls_idx]
                        if cls_name.lower() != "healthy" and conf_score > 0:
                            detections.append({
                                "class": cls_name,
                                "confidence": round(conf_score, 2)
                            })

                if len(detections) > 0:
                    os.makedirs("static/detections", exist_ok=True)
                    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                    image_filename = f"detection_{timestamp}.jpg"
                    image_path = f"static/detections/{image_filename}"
                    cv2.imwrite(image_path, annotated_frame)

                    # ✅ Encode image in base64
                    with open(image_path, "rb") as f:
                        img_base64 = base64.b64encode(f.read()).decode('utf-8')

                    try:
                        detections_collection.insert_one({
                            "email": user_email,
                            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "source": "live",
                            "disease": detections[0]["class"],
                            "confidence": detections[0]["confidence"],
                            "image_filename": image_filename,
                            "detections": detections,
                            "image": img_base64
                        })
                        print(f"[INFO] Saved detection to MongoDB: {detections[0]['class']}")
                    except Exception as e:
                        print(f"[ERROR] MongoDB insert failed: {e}")

        time.sleep(0.1)


def gen_frames():
    global annotated_frame
    while True:
        if annotated_frame is None:
            time.sleep(0.005)
            continue
        ret, buffer = cv2.imencode('.jpg', annotated_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if not ret:
            continue
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')


# ================= USER LOGIN =================
@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password")
    firstName = data.get("firstName")
    lastName = data.get("lastName")

    # Check if user already exists
    if users_collection.find_one({"email": email}):
        return jsonify({"ok": False, "error": "Email already registered."}), 409

    # Hash password
    pw_hash = generate_password_hash(password)

    # Insert user into MongoDB
    users_collection.insert_one({
        "email": email,
        "password_hash": pw_hash,
        "firstName": firstName,
        "lastName": lastName,
        "created_at": datetime.utcnow()
    })

    return jsonify({"ok": True, "message": "User registered successfully!"}), 201

@app.route('/api/login', methods=['POST'])
def api_login():
    # get JSON data safely
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = (data.get("password") or "").strip()

    if not email or not password:
        return jsonify({"ok": False, "error": "Email and password required."}), 400

    # Demo credentials
    if email == "abc" and password == "123":
        demo_user = {"email": "abc", "firstName": "Demo"}
        token = "demo-token"
        session['email'] = email  # ✅ save in session
        return jsonify({"ok": True, "token": token, "user": demo_user}), 200

    # Check real user in MongoDB
    user = users_collection.find_one({"email": email})
    if not user:
        return jsonify({"ok": False, "error": "Invalid email or password."}), 401

    if not check_password_hash(user.get("password_hash", ""), password):
        return jsonify({"ok": False, "error": "Invalid email or password."}), 401

    # create a simple token
    token = os.urandom(24).hex()
    users_collection.update_one(
        {"_id": user["_id"]},
        {"$set": {"last_login": datetime.utcnow()}}
    )

    user_safe = {
        "email": user["email"],
        "firstName": user.get("firstName", ""),
        "lastName": user.get("lastName", "")
    }

    session['email'] = email  # ✅ save user in session

    return jsonify({"ok": True, "token": token, "user": user_safe}), 200


@app.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    try:
        data = request.get_json()
        email = (data.get('email') or "").strip().lower()
        new_password = (data.get('newPassword') or "").strip()

        # Check if user exists
        user = users_collection.find_one({"email": email})
        if not user:
            return jsonify({"ok": False, "message": "No account found with this email."}), 404

        # Hash the new password
        new_pw_hash = generate_password_hash(new_password)

        # Update the password in MongoDB
        users_collection.update_one({"email": email}, {"$set": {"password_hash": new_pw_hash}})

        return jsonify({"ok": True, "message": "Password updated successfully! Please log in with your new password."}), 200

    except Exception as e:
        print("Error:", e)
        return jsonify({"ok": False, "message": "Server error. Please try again later."}), 500

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/home')
def home():
    return render_template('home.html')

@app.route("/autonomous")
def autonomous():
    return render_template("autonomous.html")

@app.route("/prediction")
def prediction():
    return render_template("prediction.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/drone")
def drone():
    return render_template("drone.html")

@app.route("/help")
def help():
    return render_template("help.html")

# -------------------- Manual Control Routes --------------------

@app.route("/start", methods=["POST"])
def start_drone():
    global current_thread, stop_event
    action = request.form.get("action")
    if not action:
        return redirect(url_for("drone"))

    # Stop previous thread if running
    if current_thread and current_thread.is_alive():
        if stop_event: stop_event.set()
        current_thread.join()

    stop_event = threading.Event()
    packet_list = {
        "start": start_hex_list,
        "stop": stop_hex_list,
        "forward": forward,
        "backward": backward,
        "left": left,
        "right": right,
        "up": up_hex_list,
        "down": down,
        "right_backrward":right_backrward,
        "left_forward":left_forward,
        "left_backrward":left_backrward,
        "right_forward":right_forward
    }.get(action, start_hex_list)

    current_thread = threading.Thread(target=stream_packets, args=(packet_list, stop_event, 0.05))
    current_thread.start()
    return redirect(url_for("drone"))

@app.route("/stop_manual", methods=["POST"])
def stop_manual():
    global stop_event, current_thread
    if stop_event: stop_event.set()
    if current_thread: current_thread.join()
    current_thread = None
    stop_event = None
    return redirect(url_for("drone"))

# -------------------- Autonomous Control Routes --------------------
@app.route("/startseq", methods=["POST"])
def startseq():
    t = threading.Thread(target=lambda: stream_packets(start_hex_list, threading.Event(), 0.08))
    t.start()
    return ("",204)

@app.route("/move", methods=["POST"])
def move():
    global current_thread, stop_event
    data = request.get_json(force=True)
    pts = data.get("points",[])
    speed = float(data.get("speed_m_s",1.0))
    if not pts or len(pts)<2:
        return jsonify({"status":"need at least 2 points"}),400
    if current_thread and current_thread.is_alive():
        if stop_event: stop_event.set()
        current_thread.join(timeout=2.0)
    seq = []
    for i in range(len(pts)-1):
        a=pts[i]; b=pts[i+1]
        ax, ay, az = float(a.get("x",0)), float(a.get("y",0)), float(a.get("z",0))
        bx, by, bz = float(b.get("x",0)), float(b.get("y",0)), float(b.get("z",0))
        dz = by - ay
        if dz>0.01: seq.append((up_hex_list, dz*METER_TO_SECONDS_UP))
        elif dz<-0.01: seq.append((down, abs(dz)*METER_TO_SECONDS_DOWN))
        dx=bx-ax; dy=bz-az
        horiz_dist=math.hypot(dx,dy)
        duration=horiz_dist/max(0.01,speed)
        packets=choose_packet_list(dx,dy,dz)
        seq.append((packets, max(0.05,duration)))
    stop_event=threading.Event()
    current_thread=threading.Thread(target=play_sequence, args=(seq,stop_event))
    current_thread.start()
    return jsonify({"status":"sequence started","segments":len(seq)})

@app.route("/stop_auto", methods=["POST"])
def stop_auto():
    global stop_event
    if stop_event: stop_event.set()
    return ("",204)

# -------------------- YOLO Detection Routes --------------------
@app.route('/disease')
def disease():
    return render_template('disease.html', input_img=None, output_img=None, detections=None)


@app.route('/predict-image', methods=['POST'])
def predict_image():
    # ✅ Step 1: Check if user is logged in
    if 'email' not in session:
        return redirect(url_for('login'))

    user_email = session['email']

    # ✅ Step 2: Check uploaded image
    if 'image' not in request.files or request.files['image'].filename == '':
        return "No image uploaded or selected", 400

    image = request.files['image']

    # ✅ Step 3: Generate unique filenames
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    input_filename = f"input_{timestamp}.jpg"
    output_filename = f"predicted_{timestamp}.jpg"

    input_path = os.path.join(UPLOAD_FOLDER, input_filename)
    output_path = os.path.join(PREDICTED_FOLDER, output_filename)

    # Save uploaded image
    image.save(input_path)

    try:
        # ✅ Step 4: Run YOLO prediction
        results = model.predict(input_path, conf=0.1)
        annotated_image = results[0].plot()
        cv2.imwrite(output_path, annotated_image)

        # ✅ Process detections
        merged_detections = {}
        if results[0].boxes is not None and len(results[0].boxes) > 0:
            for box in results[0].boxes:
                cls_idx = int(box.cls[0])
                conf_score = float(box.conf[0]) * 100
                cls_name = model.names[cls_idx]
                if cls_name not in merged_detections or conf_score > merged_detections[cls_name]:
                    merged_detections[cls_name] = round(conf_score, 2)

            pred_class = list(merged_detections.keys())[0]
            conf_score = merged_detections[pred_class]
        else:
            merged_detections = {"Healthy": 100.0}
            pred_class = "Healthy"
            conf_score = 100.0

    except Exception as e:
        print("Prediction error:", e)
        merged_detections = {"No Detection": 0.0}
        pred_class = "No Detection"
        conf_score = 0.0
        annotated_image = None

    # ✅ Step 5: Encode annotated image as base64 for MongoDB
    if os.path.exists(output_path):
        with open(output_path, "rb") as img_file:
            img_base64 = base64.b64encode(img_file.read()).decode('utf-8')
    else:
        img_base64 = None

    # Prepare detection info
    detections = [{"class": k, "confidence": v} for k, v in merged_detections.items()]
    treatment = treatments.get(pred_class.lower(), treatments.get("no_detection"))

    # ✅ Step 6: Save record in MongoDB (works for both upload & live stream)
    detections_collection.insert_one({
        "email": user_email,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": "upload",
        "filename": input_filename,
        "image_filename": output_filename,
        "detections": detections,
        "image": img_base64,
        "disease": pred_class,
        "confidence": conf_score,
        "treatment": treatment
    })

    # ✅ Step 7: Render HTML template with results
    return render_template(
        'disease.html',
        input_img=f"uploads/{input_filename}",
        output_img=f"predicted/{output_filename}",
        detections=detections,
        treatment=treatment
    )


# @app.route('/predict-image', methods=['POST'])
# def predict_image():
#     # Step 1: Check if user is logged in
#     if 'email' not in session:
#         return redirect(url_for('login'))

#     user_email = session['email']

#     # Step 2: Check uploaded image
#     if 'image' not in request.files or request.files['image'].filename == '':
#         return "No image uploaded or selected", 400

#     image = request.files['image']

#     # Step 3: Generate unique filenames
#     timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
#     input_filename = f"input_{timestamp}.jpg"
#     output_filename = f"predicted_{timestamp}.jpg"

#     input_path = os.path.join(UPLOAD_FOLDER, input_filename)
#     output_path = os.path.join(PREDICTED_FOLDER, output_filename)

#     # Save uploaded image
#     image.save(input_path)

#     try:
#         # Step 4: Run YOLO prediction
#         results = model.predict(input_path, conf=0.1)
#         annotated_image = results[0].plot()
#         cv2.imwrite(output_path, annotated_image)

#         # Determine detected class
#         if len(results[0].boxes) > 0:
#             cls_idx = int(results[0].boxes.cls[0])
#             pred_class = model.names[cls_idx]
#             conf_score = round(float(results[0].boxes.conf[0]) * 100, 2)
#         else:
#             pred_class = "Healthy"
#             conf_score = 100.0

#     except Exception as e:
#         print("Prediction error:", e)
#         pred_class = "No Detection"
#         conf_score = 0.0
#         annotated_image = None

#     # Step 5: Encode annotated image for MongoDB
#     if os.path.exists(output_path):
#         with open(output_path, "rb") as img_file:
#             img_base64 = base64.b64encode(img_file.read()).decode('utf-8')
#     else:
#         img_base64 = None

#     # Prepare detection info
#     detections = [{"class": pred_class, "confidence": conf_score}]
#     treatment = treatments.get(pred_class.lower(), treatments.get("no_detection"))

#     # Step 6: Save record in MongoDB
#     detections_collection.insert_one({
#         "email": user_email,
#         "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
#         "source": "upload",
#         "filename": input_filename,
#         "image_filename": output_filename,
#         "detections": detections,
#         "image": img_base64,
#         "disease": pred_class,
#         "confidence": conf_score,
#         "treatment": treatment
#     })

#     # Step 7: Render HTML template
#     return render_template(
#         'disease.html',
#         input_img=f"uploads/{input_filename}",
#         output_img=f"predicted/{output_filename}",
#         detections=detections,
#         treatment=treatment
#     )


@app.route('/live_feed')
def live_feed():
    # Make sure the user is logged in
    if 'email' not in session:
        return redirect('/login')

    user_email = session['email']

    # Start YOLO processing in a separate thread if not already running
    if not hasattr(app, 'yolo_thread'):
        app.yolo_thread = threading.Thread(target=yolo_processor, args=(user_email,), daemon=True)
        app.yolo_thread.start()

    # Start streaming the frames
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/monthly')
def monthly():
    # ✅ Step 1: Check login
    if 'email' not in session:
        return redirect(url_for('login'))

    user_email = session['email']  # get logged in user email

    # ✅ Step 2: Get current month (YYYY-MM)
    current_month = datetime.now().strftime("%Y-%m")

    # ✅ Step 3: Fetch records for this user and month
    user_records = detections_collection.find({
        "email": user_email,
        "timestamp": {"$regex": f"^{current_month}"}
    }).sort("timestamp", -1)

    records = list(user_records)
    for r in records:
        r["_id"] = str(r["_id"])  # convert ObjectId to string for template

    # ✅ Step 4: Render template
    return render_template("monthly.html", records=records)



# -------------------- Run App --------------------
if __name__ == "__main__":
    threading.Thread(target=camera_reader, daemon=True).start()
    threading.Thread(target=yolo_processor, daemon=True).start()
    app.run(host="0.0.0.0", port=5000, debug=False)