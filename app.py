from flask import Flask, render_template, request
import os
import hashlib
import json
import qrcode

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
QR_FOLDER = "static/qr"
DB_FILE = "database.json"

# Ensure folders exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(QR_FOLDER, exist_ok=True)

# ---------------- HASH FUNCTION ----------------
def generate_hash(filepath):
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        while True:
            chunk = f.read(4096)
            if not chunk:
                break
            sha256.update(chunk)
    return sha256.hexdigest()

# ---------------- IPFS FUNCTION ----------------
def upload_to_ipfs(filepath):
    try:
        result = os.popen(f'ipfs add "{filepath}"').read()
        parts = result.split()
        if len(parts) > 1:
            return parts[1]
        else:
            return "CID_NOT_AVAILABLE"
    except:
        return "IPFS_OFFLINE"

# ---------------- HOME PAGE ----------------
@app.route("/")
def index():
    return render_template("index.html")

# ---------------- UPLOAD ROUTE ----------------
@app.route("/upload", methods=["POST"])
def upload():
    file = request.files["file"]

    if not file:
        return "Upload Failed"

    # Save file
    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(filepath)

    # Generate hash
    file_hash = generate_hash(filepath)

    # Upload to IPFS
    cid = upload_to_ipfs(filepath)

    # Generate QR
    qr_data = f"{file.filename} | {cid}"
    qr_img = qrcode.make(qr_data)
    qr_path = os.path.join(QR_FOLDER, file.filename + ".png")
    qr_img.save(qr_path)

    # Load database
    data = {}
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            try:
                data = json.load(f)
            except:
                data = {}

    # Store data
    data[file.filename] = {
        "hash": file_hash,
        "cid": cid,
        "qr": qr_path
    }

    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

    # 👉 NEW: render result page
    return render_template(
        "result.html",
        filename=file.filename,
        hash=file_hash,
        cid=cid,
        qr="/" + qr_path
    )

# ---------------- VERIFY ROUTE ----------------
@app.route("/verify", methods=["GET", "POST"])
def verify():
    if request.method == "GET":
        return render_template("verify.html")

    filename = request.form["filename"]

    if not os.path.exists(DB_FILE):
        return "<h3>No records found</h3>"

    with open(DB_FILE, "r") as f:
        data = json.load(f)

    if filename not in data:
        return """
        <div style='text-align:center;margin-top:100px;font-family:Poppins'>
        <h2 style='color:red;'>❌ Certificate NOT FOUND</h2>
        <a href='/verify'>Try Again</a>
        </div>
        """

    stored_hash = data[filename]["hash"]
    filepath = os.path.join(UPLOAD_FOLDER, filename)

    if not os.path.exists(filepath):
        return "<h3>File missing locally</h3>"

    current_hash = generate_hash(filepath)

    # 👉 VALID / TAMPERED RESULT UI
    if stored_hash == current_hash:
        return f"""
        <div style='text-align:center;margin-top:100px;font-family:Poppins'>
        <h2 style='color:green;'>✅ VALID CERTIFICATE</h2>
        <a href='/'>Go Home</a>
        </div>
        """
    else:
        return f"""
        <div style='text-align:center;margin-top:100px;font-family:Poppins'>
        <h2 style='color:red;'>❌ TAMPERED CERTIFICATE</h2>
        <a href='/'>Go Home</a>
        </div>
        """

# ---------------- RUN APP ----------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
