"""Python web backend for the local DeepSeek OCR app."""
import asyncio
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from pathlib import Path

from ocr_worker_runtime import OCRWorkerClient, ProcessingCancelled
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.concurrency import run_in_threadpool
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

ROOT = Path(__file__).resolve().parent
FRONTEND_DIST = ROOT / "frontend" / "dist"
DATA = Path(os.environ.get("OCR_DATA_DIR", ROOT / "data"))
PROJECTS = DATA / "projects"
INDEX = DATA / "index.json"
PORT = int(os.environ.get("PORT", "8787"))
MAX_BODY = 64 * 1024 * 1024
LOCK = threading.RLock()
OCR_LOCK = threading.Lock()
PAUSE_EVENT = threading.Event()
CANCEL_EVENT = threading.Event()


RUN = {"runId": "", "projectId": "", "projectName": "", "phase": "idle", "status": "idle",
       "done": False, "error": "", "total": 0, "ocr_index": 0, "ocr_files": [],
       "combine_files": [], "combine_index": 0, "files": [], "failed_list": [],
       "merge_failed": [], "result": "", "retried": False, "lastFile": "",
       "lastPage": 0, "lastPages": 0, "lastTokens": 0, "lastElapsedMs": 0,
       "singlePage": False, "singlePageNumber": 0, "singlePageTotal": 0,
       "singleFile": False}
WORKER_EVENT = None
STATE_LOOP = None
STATE_SUBSCRIBERS = set()
STATE_PUBLISH_LOCK = threading.Lock()


def now_ms():
    return int(time.time() * 1000)


def empty_index():
    return {"projects": {}, "registry": {}}


def read_index():
    try:
        return json.loads(INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty_index()


def save_index(idx):
    DATA.mkdir(parents=True, exist_ok=True)
    temp = INDEX.with_suffix(".tmp")
    temp.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    temp.replace(INDEX)


def project_dir(pid):
    if not re.fullmatch(r"P-[\w-]+", str(pid or "")):
        raise ValueError("invalid project id")
    return PROJECTS / pid


def upload_path(pid, fid, name):
    safe = re.sub(r'[\\/:*?"<>|]', "_", str(name or "file"))
    return project_dir(pid) / "uploads" / (str(fid) + "-" + safe)


def project_info(pid, p):
    files = p.get("files", [])
    return {"id": pid, "name": p.get("name"), "fileCount": len(files),
            "processedCount": sum(bool(f.get("processed")) for f in files),
            "createdAt": p.get("createdAt", 0), "updatedAt": p.get("updatedAt", 0)}


def list_projects():
    idx = read_index()
    return sorted((project_info(pid, p) for pid, p in idx["projects"].items()),
                  key=lambda p: p["updatedAt"], reverse=True)


def get_project(pid):
    idx = read_index()
    p = idx["projects"].get(pid)
    if not p:
        return None
    return {"id": pid, "name": p.get("name"), "files": p.get("files", []),
            "registryHashes": list(idx.get("registry", {}).keys()), "lastResult": p.get("lastResult")}


def create_project(name):
    name = str(name or "").strip()[:60]
    if not name:
        return {"status": "failed", "reason": "no-name"}
    idx = read_index()
    if any(p.get("name") == name for p in idx["projects"].values()):
        return {"status": "failed", "reason": "project-exists"}
    pid = "P-" + uuid.uuid4().hex[:12]
    d = project_dir(pid)
    for part in ("uploads", "ocr", "download"):
        (d / part).mkdir(parents=True, exist_ok=True)
    stamp = now_ms()
    idx["projects"][pid] = {"name": name, "createdAt": stamp, "updatedAt": stamp, "files": []}
    save_index(idx)
    return {"status": "success", "project": project_info(pid, idx["projects"][pid])}


def rename_project(pid, name):
    name = str(name or "").strip()[:60]
    if not name:
        return {"status": "failed", "reason": "no-name"}
    idx = read_index()
    p = idx["projects"].get(pid)
    if not p:
        return {"status": "failed", "reason": "not-found"}
    if any(key != pid and other.get("name") == name for key, other in idx["projects"].items()):
        return {"status": "failed", "reason": "project-exists"}
    p["name"], p["updatedAt"] = name, now_ms()
    save_index(idx)
    return {"status": "success", "project": project_info(pid, p)}


def delete_project(pid):
    idx = read_index()
    if pid not in idx["projects"]:
        return {"status": "failed", "reason": "not-found"}
    del idx["projects"][pid]
    save_index(idx)
    shutil.rmtree(project_dir(pid), ignore_errors=True)
    return {"status": "success"}


def upload_files(pid, files):
    idx = read_index()
    p = idx["projects"].get(pid)
    if not p:
        return {"stored": [], "skipped": [], "failed": [{"name": "?", "error": "project-not-found"}]}
    existing = {f.get("hash") for f in p.get("files", []) if f.get("hash")}
    stored, skipped, failed = [], [], []
    for f in files or []:
        name = str(f.get("name") or "file")
        digest = f.get("hash") or ""
        if digest and digest in existing:
            skipped.append({"name": name, "hash": digest})
            continue
        try:
            content = __import__("base64").b64decode(f.get("data", ""), validate=True)
            if not content:
                raise ValueError("empty file")
            fid = "f-" + uuid.uuid4().hex[:12]
            target = upload_path(pid, fid, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            p.setdefault("files", []).append({"id": fid, "name": name, "size": f.get("size") or len(content),
                "mime": f.get("mime"), "hash": digest, "addedAt": now_ms(), "processed": False,
                "ocrDocId": None, "ocrFile": None, "error": None})
            if digest:
                existing.add(digest)
            stored.append(name)
        except Exception as exc:
            failed.append({"name": name, "error": str(exc)})
    p["updatedAt"] = now_ms()
    save_index(idx)
    return {"stored": stored, "skipped": skipped, "failed": failed}


def remove_file(pid, fid):
    idx = read_index()
    p = idx["projects"].get(pid)
    if not p:
        return {"status": "failed", "message": "not-found"}
    found = next((f for f in p.get("files", []) if f.get("id") == fid), None)
    if not found:
        return {"status": "failed", "message": "not-found"}
    p["files"].remove(found)
    for path in (upload_path(pid, fid, found.get("name")), project_dir(pid) / "ocr" / (fid + ".md")):
        path.unlink(missing_ok=True)
    p["updatedAt"] = now_ms()
    save_index(idx)
    return {"status": "success", "removed": found.get("name")}


def worker_event(ev):
    global WORKER_EVENT
    WORKER_EVENT = {**ev, "at": now_ms()}
    with LOCK:
        if ev.get("event") == "control" and ev.get("status") == "paused":
            RUN["status"] = "paused"
        if ev.get("event") in ("progress", "heartbeat") and RUN["phase"] == "ocr":
            RUN["lastFile"] = ev.get("file", RUN["lastFile"])
            RUN["lastPage"] = ev.get("page", 0)
            RUN["lastPages"] = ev.get("pages", 0)
            RUN["lastElapsedMs"] = ev.get("elapsed_ms", 0)
            RUN["lastTokens"] = ev.get("tokens", RUN["lastTokens"])
        if ev.get("event") == "load" and ev.get("phase") == "done":
            RUN["percent"] = min(60, RUN.get("percent", 0)) or 5
    publish_state()


def _publish_state_snapshot(snapshot):
    for subscriber in tuple(STATE_SUBSCRIBERS):
        if subscriber.full():
            try:
                subscriber.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            subscriber.put_nowait(snapshot)
        except asyncio.QueueFull:
            pass


def publish_state():
    loop = STATE_LOOP
    if loop is None or loop.is_closed() or not STATE_SUBSCRIBERS:
        return
    try:
        with STATE_PUBLISH_LOCK:
            snapshot = state()
            loop.call_soon_threadsafe(_publish_state_snapshot, snapshot)
    except RuntimeError:
        # The server can be shutting down while a worker finishes.
        pass


async def state_socket(websocket: WebSocket):
    global STATE_LOOP
    await websocket.accept()
    STATE_LOOP = asyncio.get_running_loop()
    subscriber = asyncio.Queue(maxsize=1)
    try:
        subscriber.put_nowait(await run_in_threadpool(state))
        STATE_SUBSCRIBERS.add(subscriber)
        await run_in_threadpool(publish_state)

        async def send_updates():
            while True:
                await websocket.send_json(await subscriber.get())

        async def watch_disconnect():
            while True:
                message = await websocket.receive()
                if message["type"] == "websocket.disconnect":
                    return

        sender = asyncio.create_task(send_updates())
        receiver = asyncio.create_task(watch_disconnect())
        done, pending = await asyncio.wait(
            (sender, receiver), return_when=asyncio.FIRST_COMPLETED
        )
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for task in done:
            task.result()
    except WebSocketDisconnect:
        pass
    finally:
        STATE_SUBSCRIBERS.discard(subscriber)


def wait_while_paused():
    while PAUSE_EVENT.is_set():
        if CANCEL_EVENT.is_set():
            return False
        changed = False
        with LOCK:
            if RUN["status"] == "pausing":
                RUN["status"] = "paused"
                changed = True
        if changed:
            publish_state()
        time.sleep(0.1)
    return not CANCEL_EVENT.is_set()


def finish_cancelled():
    PAUSE_EVENT.clear()
    with LOCK:
        RUN.update(phase="stopped", status="stopped", done=True)
    publish_state()


OCR_WORKER = OCRWorkerClient(worker_event)


def state():
    status = OCR_WORKER.status()
    with LOCK:
        total = RUN["total"]
        phase = RUN["phase"]
        if phase == "ocr":
            percent = min(60, round(RUN["ocr_index"] / total * 60)) if total else 0
        elif phase == "combine":
            n = len(RUN["combine_files"])
            percent = min(99, round(60 + RUN["combine_index"] / n * 39)) if n else 60
        elif phase == "finalizing":
            percent = 99
        else:
            percent = 100 if phase == "done" else 0
        return {"runId": RUN["runId"], "projectId": RUN["projectId"], "projectName": RUN["projectName"],
            "files": RUN["files"], "total": total, "ocrDone": RUN["ocr_index"],
            "combineTotal": len(RUN["combine_files"]), "combineDone": RUN["combine_index"],
            "processed": RUN["ocr_index"] if phase == "ocr" else RUN["combine_index"], "percent": percent,
            "phase": phase, "status": RUN["status"], "done": RUN["done"], "result": RUN["result"],
            "error": RUN["error"], "failed": RUN["failed_list"], "mergeFailed": RUN["merge_failed"],
            "failedDocs": [], "gpu": status.get("gpu"), "workerLoaded": status.get("loaded"),
            "workerLoading": status.get("loading"), "workerLoadSeconds": status.get("loadSeconds"),
            "workerLoadPhase": status.get("loadPhase"), "workerLoadError": status.get("loadError"),
            "workerStats": status.get("stats"), "workerEvent": WORKER_EVENT,
            "lastFile": RUN["lastFile"], "lastPage": RUN["lastPage"], "lastPages": RUN["lastPages"],
            "lastTokens": RUN["lastTokens"], "lastElapsedMs": RUN["lastElapsedMs"],
            "singlePage": RUN["singlePage"], "singlePageNumber": RUN["singlePageNumber"],
            "singlePageTotal": RUN["singlePageTotal"], "singleFile": RUN["singleFile"]}


def record_ocr(item, text):
    path = project_dir(item["projectId"]) / "ocr" / (item["id"] + ".md")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    idx = read_index()
    p = idx["projects"].get(item["projectId"])
    f = next((f for f in p.get("files", []) if f.get("id") == item["id"]), None) if p else None
    if f:
        f.update(processed=True, processedAt=now_ms(), ocrDocId=item["id"], ocrFile=str(path), error=None)
        p["updatedAt"] = now_ms()
    if item.get("hash") and item["hash"] not in idx["registry"]:
        idx["registry"][item["hash"]] = {"ocrFile": str(path), "name": item["name"], "created": now_ms()}
    save_index(idx)
    item.update(ocrFile=str(path), ready=True, error=None)


def process_single_page(pid, file_id, page_number, run_id):
    try:
        project_dir(pid)
    except ValueError:
        return {"status": "failed", "reason": "wrong-project-id"}
    if isinstance(page_number, bool) or not (
        isinstance(page_number, int)
        or (isinstance(page_number, str) and re.fullmatch(r"\d+", page_number))
    ):
        return {"status": "failed", "reason": "invalid-page-number"}
    page_number = int(page_number)
    if page_number < 1:
        return {"status": "failed", "reason": "invalid-page-number"}
    if not OCR_LOCK.acquire(blocking=False):
        return {"status": "failed", "reason": "busy"}

    idx = read_index()
    project = idx["projects"].get(pid)
    if not project:
        OCR_LOCK.release()
        return {"status": "failed", "reason": "wrong-project-id"}
    item = next((f for f in project.get("files", []) if f.get("id") == file_id), None)
    if not item:
        OCR_LOCK.release()
        return {"status": "failed", "reason": "file-not-found"}
    if Path(item.get("name", "")).suffix.lower() != ".pdf":
        OCR_LOCK.release()
        return {"status": "failed", "reason": "pdf-required"}
    src_path = upload_path(pid, file_id, item["name"])
    if not src_path.is_file():
        OCR_LOCK.release()
        return {"status": "failed", "reason": "file-not-found"}

    PAUSE_EVENT.clear()
    CANCEL_EVENT.clear()
    OCR_WORKER.reset_controls()
    with LOCK:
        RUN.update(
            runId=str(run_id or ""), projectId=pid, projectName=project.get("name", pid),
            phase="ocr", status="running", done=False, error="", total=1, ocr_index=0,
            ocr_files=[], combine_files=[], combine_index=0,
            files=[{"name": item["name"], "progress": False, "reused": False, "error": None}],
            failed_list=[],
            merge_failed=[], result="", retried=False, lastFile=item["name"],
            lastPage=0, lastPages=0, lastTokens=0, lastElapsedMs=0,
            singlePage=True, singlePageNumber=page_number, singlePageTotal=0, singleFile=False,
        )
    publish_state()
    threading.Thread(
        target=process_single_page_thread,
        args=(pid, item, str(src_path), page_number),
        daemon=True,
    ).start()
    return {"status": "started", "total": 1}


def process_single_page_thread(pid, item, src_path, page_number):
    try:
        result = OCR_WORKER.handle(
            {"op": "ocr", "file": src_path, "page_number": page_number}
        )
        if not result.get("ok"):
            raise RuntimeError(result.get("error", "OCR failed"))
        if CANCEL_EVENT.is_set():
            finish_cancelled()
            return

        page_total = int(result.get("pages") or page_number)
        RUN["singlePageTotal"] = page_total
        download_dir = project_dir(pid) / "download"
        download_dir.mkdir(parents=True, exist_ok=True)
        stem = re.sub(r'[\\/:*?"<>|]', "_", Path(item["name"]).stem).strip(" .") or "document"
        stamp = time.strftime("%Y%m%d-%H%M%S")
        base_name = f"{stem}-page-{page_number}-{stamp}-{uuid.uuid4().hex[:4]}"
        markdown_path = download_dir / (base_name + ".md")
        markdown_path.write_text(result["text"].strip() + "\n", encoding="utf-8")
        result_name = markdown_path.name
        docx_path = download_dir / (base_name + ".docx")
        try:
            subprocess.run(
                [sys.executable, str(ROOT / "md_to_docx.py"), str(markdown_path), str(docx_path), base_name],
                cwd=ROOT, check=True, capture_output=True, text=True,
            )
            result_name = docx_path.name
        except Exception as exc:  # noqa: BLE001
            print("[docx] page conversion failed:", exc, file=sys.stderr)

        RUN.update(
            files=[{"name": item["name"], "progress": True, "reused": False, "error": None}],
            ocr_index=1, failed_list=[],
            result=f"/api/download/{pid}/{urllib.parse.quote(result_name)}",
            phase="done", status="success", done=True,
        )
    except ProcessingCancelled:
        finish_cancelled()
        return
    except Exception as exc:  # noqa: BLE001
        error = str(exc)
        page_range = re.fullmatch(r"page-number-out-of-range:(\d+)", error)
        if page_range:
            RUN["singlePageTotal"] = int(page_range.group(1))
        RUN.update(
            files=[{"name": item["name"], "progress": False, "reused": False, "error": error}],
            failed_list=[],
            phase="done", status="failed", error=error, done=True,
        )
    finally:
        publish_state()
        OCR_LOCK.release()


def combine_files(pid, pname, files):
    if CANCEL_EVENT.is_set():
        finish_cancelled()
        return
    if not files:
        RUN.update(phase="done", status="failed", error="no-ocr-files", done=True)
        publish_state()
        return
    files = sorted(files, key=lambda f: f["name"].casefold())
    outdir = project_dir(pid) / "download"
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name = (pname or "CombinedFile") + "-" + stamp
    parts = []
    RUN["combine_files"] = files
    RUN["combine_index"] = 0
    publish_state()
    for item in files:
        if not wait_while_paused():
            finish_cancelled()
            return
        try:
            text = Path(item["ocrFile"]).read_text(encoding="utf-8").strip()
        except OSError:
            text = ""
        if not text:
            RUN["merge_failed"].append(item["name"])
            publish_state()
            continue
        parts.append("file name: " + item["name"] + "\n\n" + text)
        RUN["combine_index"] += 1
        publish_state()
    if not wait_while_paused():
        finish_cancelled()
        return
    RUN.update(phase="finalizing", status="running")
    publish_state()
    md = outdir / (name + ".md")
    md.write_text("\n\n---\n\n".join(parts) + "\n", encoding="utf-8")
    docx = outdir / (name + ".docx")
    result_name = md.name
    try:
        subprocess.run([sys.executable, str(ROOT / "md_to_docx.py"), str(md), str(docx), name],
                       cwd=ROOT, check=True, capture_output=True, text=True)
        result_name = docx.name
    except Exception as exc:
        print("[docx] conversion failed:", exc, file=sys.stderr)
    if CANCEL_EVENT.is_set():
        finish_cancelled()
        return
    RUN.update(result=f"/api/download/{pid}/{urllib.parse.quote(result_name)}", phase="done", status="success", done=True)
    idx = read_index()
    p = idx["projects"].get(pid)
    if p:
        p["lastResult"] = {"url": RUN["result"], "name": name, "at": now_ms()}
        p["updatedAt"] = now_ms()
        save_index(idx)
    publish_state()


def process_run(pid, run_id, selected=None, force_selected=False):
    if not OCR_LOCK.acquire(blocking=False):
        return {"status": "failed", "reason": "busy"}
    idx = read_index()
    p = idx["projects"].get(pid)
    if not p:
        OCR_LOCK.release()
        return {"status": "failed", "reason": "wrong-project-id"}
    files = selected if selected is not None else p.get("files", [])
    if not files:
        OCR_LOCK.release()
        return {"status": "failed", "reason": "no-uploaded-files"}
    items = []
    for f in files:
        item = {"id": f["id"], "name": f["name"], "size": f.get("size", 0), "hash": f.get("hash"),
                "projectId": pid, "srcPath": str(upload_path(pid, f["id"], f["name"])),
                "ready": False, "reused": False, "error": None}
        if not force_selected and f.get("processed") and f.get("ocrFile"):
            item.update(ocrFile=f["ocrFile"], ready=True, reused=True)
        elif not force_selected and f.get("hash") and idx.get("registry", {}).get(f["hash"], {}).get("ocrFile"):
            item.update(ocrFile=idx["registry"][f["hash"]]["ocrFile"], ready=True, reused=True)
        items.append(item)
    PAUSE_EVENT.clear()
    CANCEL_EVENT.clear()
    OCR_WORKER.reset_controls()
    with LOCK:
        RUN.update(runId=str(run_id or ""), projectId=pid, projectName=p.get("name", pid), phase="ocr",
                   status="running", done=False, error="", total=len(items), ocr_index=0,
                   ocr_files=items, combine_files=[], combine_index=0, files=[], failed_list=[],
                   merge_failed=[], result="", retried=False, singlePage=False,
                   singlePageNumber=0, singlePageTotal=0, singleFile=bool(force_selected and len(items) == 1))
    publish_state()
    threading.Thread(target=process_items, args=(items,), daemon=True).start()
    return {"status": "started", "total": len(items)}


def process_single_file(pid, file_id, run_id):
    try:
        project_dir(pid)
    except ValueError:
        return {"status": "failed", "reason": "wrong-project-id"}
    idx = read_index()
    project = idx["projects"].get(pid)
    if not project:
        return {"status": "failed", "reason": "wrong-project-id"}
    item = next((f for f in project.get("files", []) if f.get("id") == file_id), None)
    if not item:
        return {"status": "failed", "reason": "file-not-found"}
    if Path(item.get("name", "")).suffix.lower() not in (".pdf", ".png", ".jpg", ".jpeg"):
        return {"status": "failed", "reason": "unsupported-file-type"}
    if not upload_path(pid, file_id, item["name"]).is_file():
        return {"status": "failed", "reason": "file-not-found"}
    return process_run(pid, run_id, selected=[item], force_selected=True)


def process_items(items):
    try:
        for i, item in enumerate(items):
            if not wait_while_paused():
                finish_cancelled()
                return
            if item["ready"]:
                RUN["files"].append({"name": item["name"], "progress": True, "reused": True, "error": None})
                with LOCK:
                    RUN["ocr_index"] = i + 1
                publish_state()
                continue
            try:
                result = OCR_WORKER.handle({"op": "ocr", "file": item["srcPath"]})
                if not result.get("ok"):
                    raise RuntimeError(result.get("error", "OCR failed"))
                record_ocr(item, result["text"])
                RUN["files"].append({"name": item["name"], "progress": True, "reused": False, "error": None})
            except ProcessingCancelled:
                finish_cancelled()
                return
            except Exception as exc:
                item["error"] = str(exc)
                RUN["files"].append({"name": item["name"], "progress": False, "reused": False, "error": str(exc)})
            with LOCK:
                RUN["ocr_index"] = i + 1
            publish_state()
        if not wait_while_paused():
            finish_cancelled()
            return
        RUN["failed_list"] = [{"name": f["name"], "size": f["size"], "error": f.get("error") or "OCR failed",
                               "id": f["id"], "srcPath": f["srcPath"]} for f in items if not f["ready"]]
        ready = [f for f in items if f["ready"]]
        if RUN["failed_list"]:
            RUN.update(phase="decision", status="needs_decision")
        else:
            RUN.update(phase="combine", status="running")
        publish_state()
        if not RUN["failed_list"]:
            combine_files(RUN["projectId"], RUN["projectName"], ready)
    except Exception as exc:
        RUN.update(phase="done", status="failed", error=str(exc), done=True)
        publish_state()
    finally:
        OCR_LOCK.release()


async def get_route(request: Request):
    path = request.url.path
    try:
        if path in ("/", "/index.html"):
            built_index = FRONTEND_DIST / "index.html"
            if not built_index.is_file():
                return HTMLResponse(
                    "<h1>Frontend build not found</h1>"
                    "<p>From the project folder, run "
                    "<code>cd frontend; npm ci; npm run build</code>, then restart the server.</p>",
                    status_code=503,
                )
            return FileResponse(built_index)
        if path == "/api/projects":
            return JSONResponse(await run_in_threadpool(list_projects))
        if path == "/api/project":
            obj = await run_in_threadpool(get_project, request.query_params.get("id", ""))
            return JSONResponse(obj, status_code=200 if obj else 404)
        if path == "/api/state":
            return JSONResponse(await run_in_threadpool(state))
        if path == "/api/status":
            return JSONResponse(await run_in_threadpool(OCR_WORKER.status))
        match = re.fullmatch(r"/api/(download|file)/([^/]+)/(.+)", path)
        if match:
            kind, pid, tail = match.groups()
            if kind == "download":
                file_path = project_dir(pid) / "download" / Path(tail).name
            else:
                project = await run_in_threadpool(get_project, pid)
                entry = next((f for f in project["files"] if f["id"] == tail), None) if project else None
                if not entry:
                    return JSONResponse({"error": "not found"}, status_code=404)
                file_path = upload_path(pid, tail, entry["name"])
            if not file_path.is_file():
                return JSONResponse({"error": "not found"}, status_code=404)
            return FileResponse(file_path, filename=file_path.name if kind == "download" else None,
                                media_type=mimetypes.guess_type(file_path.name)[0] or "application/octet-stream")
        return JSONResponse({"error": "not found"}, status_code=404)
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


async def post_route(request: Request):
    try:
        if int(request.headers.get("content-length", "0")) > MAX_BODY:
            return JSONResponse({"error": "payload too large"}, status_code=413)
        raw = await request.body()
        if len(raw) > MAX_BODY:
            return JSONResponse({"error": "payload too large"}, status_code=413)
        body = json.loads(raw) if raw else {}
        path = request.url.path
        if path == "/api/projects": out = await run_in_threadpool(create_project, body.get("name"))
        elif path == "/api/projects/rename": out = await run_in_threadpool(rename_project, body.get("id"), body.get("name"))
        elif path == "/api/projects/delete": out = await run_in_threadpool(delete_project, body.get("id"))
        elif path == "/api/upload": out = await run_in_threadpool(upload_files, body.get("projectId"), body.get("files"))
        elif path == "/api/files/remove": out = await run_in_threadpool(remove_file, body.get("projectId"), body.get("fileId"))
        elif path == "/api/process": out = await run_in_threadpool(process_run, body.get("projectId"), body.get("runId"))
        elif path == "/api/process-file":
            out = await run_in_threadpool(
                process_single_file, body.get("projectId"), body.get("fileId"), body.get("runId")
            )
        elif path == "/api/process-page":
            out = await run_in_threadpool(
                process_single_page, body.get("projectId"), body.get("fileId"),
                body.get("pageNumber"), body.get("runId"),
            )
        elif path == "/api/merge":
            pid = body.get("projectId"); proj = await run_in_threadpool(get_project, pid)
            if not proj: out = {"status": "failed", "reason": "project-not-found"}
            else:
                ready = [{"name": f["name"], "ocrFile": f["ocrFile"]} for f in proj["files"] if f.get("processed") and f.get("ocrFile")]
                if not ready: out = {"status": "failed", "reason": "no-ready-files"}
                elif OCR_LOCK.acquire(blocking=False):
                    PAUSE_EVENT.clear()
                    CANCEL_EVENT.clear()
                    OCR_WORKER.reset_controls()
                    RUN.update(runId=str(body.get("runId") or ""), projectId=pid, projectName=proj["name"], phase="combine", status="running", done=False, error="", files=[], failed_list=[], merge_failed=[], singlePage=False, singlePageNumber=0, singlePageTotal=0, singleFile=False)
                    threading.Thread(target=combine_thread, args=(pid, proj["name"], ready), daemon=True).start()
                    out = {"status": "started", "total": len(ready)}
                else: out = {"status": "failed", "reason": "busy"}
        elif path == "/api/pause":
            if RUN["done"] or RUN["phase"] not in ("ocr", "combine"):
                out = {"status": "failed", "reason": "not-running"}
            elif RUN["status"] in ("paused", "pausing"):
                out = {"status": RUN["status"]}
            else:
                PAUSE_EVENT.set()
                OCR_WORKER.pause()
                with LOCK:
                    RUN["status"] = "pausing"
                out = {"status": "pausing"}
        elif path == "/api/resume":
            if RUN["status"] not in ("paused", "pausing"):
                out = {"status": "failed", "reason": "not-paused"}
            else:
                PAUSE_EVENT.clear()
                OCR_WORKER.resume()
                with LOCK:
                    RUN["status"] = "running"
                out = {"status": "running"}
        elif path == "/api/stop":
            if RUN["phase"] == "decision" and not RUN["done"]:
                CANCEL_EVENT.set()
                finish_cancelled()
                OCR_WORKER.cancel()
                out = {"status": "stopped"}
            elif RUN["phase"] in ("ocr", "combine") and not RUN["done"]:
                CANCEL_EVENT.set()
                PAUSE_EVENT.clear()
                OCR_WORKER.cancel()
                with LOCK:
                    RUN["status"] = "cancelling"
                out = {"status": "cancelling"}
            else:
                out = {"status": RUN["status"]}
        elif path == "/api/retry": out = await run_in_threadpool(retry_failed)
        elif path == "/api/resolve": out = await run_in_threadpool(resolve, body.get("action"))
        else: return JSONResponse({"error": "not found"}, status_code=404)
        if path in ("/api/process", "/api/process-file", "/api/process-page", "/api/merge", "/api/pause", "/api/resume", "/api/stop", "/api/retry", "/api/resolve"):
            await run_in_threadpool(publish_state)
        return JSONResponse(out)
    except (ValueError, json.JSONDecodeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


app = Starlette(routes=[
    WebSocketRoute("/api/state/ws", state_socket),
    Route("/", get_route, methods=["GET"]),
    Route("/index.html", get_route, methods=["GET"]),
    Route("/api/{path:path}", get_route, methods=["GET"]),
    Route("/api/{path:path}", post_route, methods=["POST"]),
    Mount("/", app=StaticFiles(directory=str(FRONTEND_DIST), check_dir=False, html=True), name="frontend"),
])


def combine_thread(pid, name, files):
    try:
        combine_files(pid, name, files)
    finally:
        OCR_LOCK.release()


def resolve(action):
    if action == "retry":
        if not OCR_LOCK.acquire(blocking=False): return {"status": "failed", "reason": "busy"}
        PAUSE_EVENT.clear()
        CANCEL_EVENT.clear()
        OCR_WORKER.reset_controls()
        items = RUN["ocr_files"]
        for item in items:
            if item.get("error"):
                item["error"] = None
                item["ready"] = False
        RUN.update(files=[], failed_list=[], phase="ocr", status="running", done=False, retried=True, ocr_index=0)
        threading.Thread(target=process_items, args=(items,), daemon=True).start()
        return {"status": "resumed", "action": action}
    if not OCR_LOCK.acquire(blocking=False): return {"status": "failed", "reason": "busy"}
    PAUSE_EVENT.clear()
    CANCEL_EVENT.clear()
    OCR_WORKER.reset_controls()
    ready = [f for f in RUN["ocr_files"] if f.get("ready")]
    RUN.update(phase="combine", status="running", done=False, files=[])
    threading.Thread(target=combine_thread, args=(RUN["projectId"], RUN["projectName"], ready), daemon=True).start()
    return {"status": "resumed", "action": action}


def retry_failed():
    if not OCR_LOCK.acquire(blocking=False): return {"status": "failed", "reason": "busy"}
    PAUSE_EVENT.clear()
    CANCEL_EVENT.clear()
    OCR_WORKER.reset_controls()
    RUN.update(phase="ocr", status="running", done=False, files=[])
    threading.Thread(target=retry_thread, daemon=True).start()
    return {"status": "started"}


def retry_thread():
    try:
        for item in RUN["ocr_files"]:
            if not wait_while_paused():
                finish_cancelled()
                return
            if not item.get("error"): continue
            try:
                result = OCR_WORKER.handle({"op": "ocr", "file": item["srcPath"]})
                if result.get("ok"):
                    record_ocr(item, result["text"])
                    RUN["files"].append({"name": item["name"], "progress": True, "error": None})
                else: RUN["files"].append({"name": item["name"], "progress": False, "error": result.get("error")})
            except ProcessingCancelled:
                finish_cancelled()
                return
            except Exception as exc:
                RUN["files"].append({"name": item["name"], "progress": False, "error": str(exc)})
            publish_state()
        if not wait_while_paused():
            finish_cancelled()
            return
        idx = read_index(); p = idx["projects"].get(RUN["projectId"])
        ready = [{"name": f["name"], "ocrFile": f["ocrFile"]} for f in (p or {}).get("files", []) if f.get("processed") and f.get("ocrFile")]
        RUN["failed_list"] = [f for f in RUN["failed_list"] if not any(r["name"] == f["name"] for r in ready)]
        if ready: combine_files(RUN["projectId"], RUN["projectName"], ready)
        else:
            RUN.update(phase="done", status="failed", done=True)
            publish_state()
    finally:
        OCR_LOCK.release()


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    PROJECTS.mkdir(parents=True, exist_ok=True)
    host = os.environ.get("HOST", "127.0.0.1")
    print(f"DeepSeek OCR app: http://{host}:{PORT}")
    print(f"Python OCR backend and model worker: {sys.executable}")
    import uvicorn
    uvicorn.run(app, host=host, port=PORT)


if __name__ == "__main__":
    main()
