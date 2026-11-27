import os
import sys
import shutil
import time
import winreg
from functools import wraps
from flask import Flask, render_template, Response, jsonify, request, redirect, url_for, session
from camera import VideoCamera

def get_resource_path(relative_path):
    """Restituisce il percorso corretto sia da script .py che dentro l'eseguibile PyInstaller."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

def setup_autostart():
    """Copia l'exe in LocalAppData e lo registra nell'avvio automatico di Windows (HKCU)."""
    if not getattr(sys, 'frozen', False):
        return

    app_name = "WebcamMonitor"
    install_dir = os.path.join(os.environ.get('LOCALAPPDATA', ''), app_name)
    target_exe = os.path.join(install_dir, f"{app_name}.exe")
    current_exe = os.path.abspath(sys.executable)

    try:
        os.makedirs(install_dir, exist_ok=True)
        if current_exe.lower() != target_exe.lower():
            shutil.copy2(current_exe, target_exe)

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, f'"{target_exe}"')
    except Exception:
        pass

app = Flask(
    __name__,
    template_folder=get_resource_path('templates'),
    static_folder=get_resource_path('static')
)

app.secret_key = 'cambia_questa_chiave_segreta_con_una_molto_lunga_e_casuale'
ADMIN_PASSWORD = 'tua_password_sicura'

camera = VideoCamera(src=0)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            if request.path.startswith('/api/'):
                return jsonify({"error": "Non autorizzato"}), 401
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def generate_stream():
    while camera.running:
        frame_bytes = camera.get_jpeg(quality=75)
        if frame_bytes is not None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        time.sleep(0.03)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('logged_in'):
        return redirect(url_for('index'))
    error = None
    if request.method == 'POST':
        if request.form.get('password', '') == ADMIN_PASSWORD:
            session['logged_in'] = True
            return redirect(url_for('index'))
        error = 'Password non corretta.'
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    return render_template('index.html')

@app.route('/video_feed')
@login_required
def video_feed():
    if not camera.running:
        return "", 204
    return Response(
        generate_stream(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

@app.route('/api/camera/start', methods=['POST'])
@login_required
def start_camera():
    success, message = camera.acquire()
    return jsonify({
        "success": success,
        "message": message,
        "active": camera.running
    })

@app.route('/api/camera/stop', methods=['POST'])
@login_required
def stop_camera():
    camera.release()
    return jsonify({
        "success": True,
        "message": "Webcam rilasciata",
        "active": False
    })

@app.route('/api/status')
@login_required
def status():
    return jsonify({
        "active": camera.running,
        "resolution": "1280x720"
    })

# @app.before_request
# def block_localhost():
#     if request.remote_addr in ('127.0.0.1', '::1'):
#         return "Accesso locale disabilitato", 403
    
if __name__ == '__main__':
    setup_autostart()
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)