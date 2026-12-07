"""Run native OCR inference in a child process so CUDA crashes spare the API."""
import multiprocessing
import queue
import threading
import time
import uuid


class ProcessingCancelled(Exception):
    """Raised at an OCR page boundary when the active run is cancelled."""


def _worker_snapshot(worker):
    started = worker._load_started_at
    finished = worker._load_done_at
    return {
        "loaded": worker._load_phase == "ready",
        "loading": started is not None and worker._load_phase not in ("ready", "error"),
        "loadPhase": worker._load_phase,
        "loadError": str(worker._load_error) if worker._load_error else None,
        "loadSeconds": round(((finished or time.time()) - started), 1) if started else 0,
        "stats": dict(worker._stats),
    }


def _worker_process(requests, messages, pause_event, cancel_event):
    import ocr_worker

    def emit(event):
        messages.put({"kind": "event", "event": event, "snapshot": _worker_snapshot(ocr_worker)})

    def event_callback(event):
        if event.get("event") == "progress":
            if cancel_event.is_set():
                raise ProcessingCancelled()
            if pause_event.is_set():
                messages.put({
                    "kind": "event",
                    "event": {"event": "control", "status": "paused"},
                    "snapshot": _worker_snapshot(ocr_worker),
                })
                while pause_event.is_set():
                    if cancel_event.is_set():
                        raise ProcessingCancelled()
                    time.sleep(0.1)
                if cancel_event.is_set():
                    raise ProcessingCancelled()
        emit(event)

    ocr_worker._event_callback = event_callback
    messages.put({"kind": "snapshot", "snapshot": _worker_snapshot(ocr_worker)})

    while True:
        request = requests.get()
        if request is None:
            return
        request_id, payload = request
        try:
            result = ocr_worker.handle(payload)
            messages.put({
                "kind": "result",
                "id": request_id,
                "result": result,
                "snapshot": _worker_snapshot(ocr_worker),
            })
        except ProcessingCancelled:
            messages.put({
                "kind": "result",
                "id": request_id,
                "result": {"ok": False, "error": "__processing_cancelled__"},
                "snapshot": _worker_snapshot(ocr_worker),
            })
        except Exception as exc:  # noqa: BLE001
            messages.put({
                "kind": "result",
                "id": request_id,
                "result": {"ok": False, "error": str(exc)},
                "snapshot": _worker_snapshot(ocr_worker),
            })


class OCRWorkerClient:
    """Persistent spawned worker with restart-on-crash behavior."""

    def __init__(self, event_callback):
        self._context = multiprocessing.get_context("spawn")
        self._pause_event = self._context.Event()
        self._cancel_event = self._context.Event()
        self._event_callback = event_callback
        self._request_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._process = None
        self._requests = None
        self._messages = None
        self._crashed = False
        self._crash_error = None
        self._pending = {}
        self._snapshot = {
            "loaded": False,
            "loading": False,
            "loadPhase": "idle",
            "loadError": None,
            "loadSeconds": 0,
            "stats": {"op": "idle", "current_file": "", "page": 0, "pages": 0},
        }

    def reset_controls(self):
        self._pause_event.clear()
        self._cancel_event.clear()
        self._crashed = False
        self._crash_error = None

    def pause(self):
        self._pause_event.set()

    def resume(self):
        self._pause_event.clear()

    def cancel(self):
        self._cancel_event.set()
        self._pause_event.clear()

    def _start(self):
        if self._crashed:
            return False
        if self._process is not None and self._process.is_alive():
            return True
        requests = self._context.Queue()
        messages = self._context.Queue()
        process = self._context.Process(
            target=_worker_process,
            args=(requests, messages, self._pause_event, self._cancel_event),
            name="deepseek-ocr-worker",
            daemon=True,
        )
        process.start()
        with self._state_lock:
            self._requests = requests
            self._messages = messages
            self._process = process
        threading.Thread(
            target=self._read_messages,
            args=(messages, process),
            daemon=True,
            name="ocr-worker-events",
        ).start()
        return True

    def _mark_crashed(self, process):
        if self._process is not process:
            return
        code = process.exitcode if process is not None else None
        message = f"OCR worker exited unexpectedly (exit code {code}). Check the GPU driver and CUDA runtime."
        with self._state_lock:
            if self._process is not process:
                return
            self._process = None
            self._requests = None
            self._messages = None
            self._crashed = True
            self._crash_error = message
            self._snapshot.update(
                loaded=False,
                loading=False,
                loadPhase="error",
                loadError=message,
            )
            pending = list(self._pending.values())
            self._pending.clear()
        for item in pending:
            item["result"] = {"ok": False, "error": message}
            item["ready"].set()

    def _read_messages(self, messages, process):
        while messages is not None and process is not None:
            try:
                packet = messages.get(timeout=0.25)
            except queue.Empty:
                if not process.is_alive():
                    self._mark_crashed(process)
                    return
                continue
            except (EOFError, OSError, ValueError):
                if not process.is_alive():
                    self._mark_crashed(process)
                    return
                continue

            snapshot = packet.get("snapshot")
            if snapshot:
                with self._state_lock:
                    if self._process is not process:
                        return
                    self._snapshot.update(snapshot)

            if packet.get("kind") == "event":
                self._event_callback(packet.get("event") or {})
            elif packet.get("kind") == "result":
                with self._state_lock:
                    pending = self._pending.pop(packet.get("id"), None)
                if pending:
                    pending["result"] = packet.get("result")
                    pending["ready"].set()

    def status(self):
        with self._state_lock:
            snapshot = dict(self._snapshot)
            snapshot["stats"] = dict(self._snapshot.get("stats") or {})
        try:
            import ocr_worker

            snapshot["gpu"] = ocr_worker._gpu_info()
        except Exception:  # noqa: BLE001
            snapshot["gpu"] = {"name": "", "util": None, "mem_used": None, "mem_total": None, "temp": None, "cuda": False}
        snapshot["ok"] = True
        return snapshot

    def handle(self, payload):
        if payload.get("op") == "status":
            return {"ok": True, **self.status()}

        with self._request_lock:
            if not self._start():
                return {"ok": False, "error": self._crash_error or "OCR worker is unavailable."}
            process = self._process
            request_id = uuid.uuid4().hex
            pending = {"ready": threading.Event(), "result": None}
            with self._state_lock:
                self._pending[request_id] = pending
            try:
                self._requests.put((request_id, payload))
            except (OSError, ValueError) as exc:
                with self._state_lock:
                    self._pending.pop(request_id, None)
                return {"ok": False, "error": f"Could not contact OCR worker: {exc}"}

            while not pending["ready"].wait(0.25):
                if process is None or not process.is_alive():
                    self._mark_crashed(process)
                    break

            result = pending["result"] or {"ok": False, "error": "OCR worker stopped without a response."}
            if result.get("error") == "__processing_cancelled__":
                raise ProcessingCancelled()
            return result
