import cv2
import threading
import time

class VideoCamera:
    def __init__(self, src=0):
        self.src = src
        self.cap = None
        self.lock = threading.Lock()
        self.frame = None
        self.running = False
        self.thread = None

    def acquire(self):
        """Tenta di aprire la webcam. Restituisce (True, msg) se libera, (False, msg) se occupata."""
        with self.lock:
            if self.running and self.cap is not None and self.cap.isOpened():
                return True, "Webcam già attiva"

            cap = cv2.VideoCapture(self.src, cv2.CAP_DSHOW)
            if not cap.isOpened():
                return False, "Webcam occupata da un'altra applicazione o non collegata"

            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            ret, frame = cap.read()
            if not ret or frame is None:
                cap.release()
                return False, "Webcam occupata (nessun frame ricevuto)"

            self.cap = cap
            self.frame = cv2.flip(frame, 1)
            self.running = True
            self.thread = threading.Thread(target=self._update, daemon=True)
            self.thread.start()
            return True, "Webcam acquisita con successo"

    def _update(self):
        while self.running:
            if self.cap is None or not self.cap.isOpened():
                break
            success, frame = self.cap.read()
            if success and frame is not None:
                flipped = cv2.flip(frame, 1)
                with self.lock:
                    self.frame = flipped
            else:
                self.release()
                break
            time.sleep(0.01)

    def release(self):
        """Spegne e libera immediatamente la webcam."""
        self.running = False
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        with self.lock:
            self.frame = None

    def get_jpeg(self, quality=80):
        with self.lock:
            if not self.running or self.frame is None:
                return None
            ret, buffer = cv2.imencode('.jpg', self.frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
            return buffer.tobytes() if ret else None