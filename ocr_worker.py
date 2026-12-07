"""DeepSeek-OCR-2 worker for the local OCR web app.

The isolated OCR worker process imports this module directly. A small optional
stdio mode is retained for standalone diagnostics:
  in:  {"id": 1, "op": "ping"}
  out: {"id": 1, "ok": true, "loaded": false}

  in:  {"id": 2, "op": "ocr", "file": "/abs/path/to/input.png"}
  out: {"id": 2, "ok": true, "text": "...", "pages": 1}
  or:  {"id": 2, "ok": false, "error": "..."}

  in:  {"id": 3, "op": "status"}
  out: {"id": 3, "ok": true, "gpu": {...}, "stats": {...}}

The worker also emits id-less event lines so the server can stream live
progress to the UI without waiting for an op to finish:
  out: {"event": "progress", "file": "...", "idx": 1, "total": 4, "page": 2, "pages": 5, "elapsed_ms": 123, "tokens": 900}

The model is loaded lazily on the first ocr op and kept in memory so a whole
batch reuses the same GPU weights. PDFs are rendered page-by-page with PyMuPDF
and each page is OCR'd separately, then concatenated.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

MODEL_DIR = os.environ.get("DEEPSEEK_MODEL_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "DeepSeek-OCR-2"))
PROMPT = "<image>\n<|grounding|>Convert the document to markdown. "
BASE_SIZE = 1024
IMAGE_SIZE = 768
PDF_RENDER_SCALE = 1.5
# Skip local crop tiles on smaller scans to trade some small-print recognition
# for speed. Set to 0 to restore the model's original crop policy.
FAST_CROP_MAX_SIDE = int(os.environ.get("DEEPSEEK_OCR_FAST_CROP_MAX_SIDE", "1280"))

# Optional speed vs. anti-repetition knob. 20 matches upstream quality; lower
# (or 0 to disable, the default) makes decoding significantly faster because the
# n-gram suppression hook is one of the biggest CPU-side stalls during generation.
# Restore upstream behavior with:  DEEPSEEK_NO_REPEAT_NGRAM=20
NO_REPEAT_NGRAM = int(os.environ.get("DEEPSEEK_NO_REPEAT_NGRAM", "0"))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass

_model = None
_tokenizer = None
_load_error = None
_load_started_at = None
_load_done_at = None
_load_phase = "idle"

_stats = {
    "op": "idle",
    "current_file": "",
    "file_index": 0,
    "file_total": 0,
    "page": 0,
    "pages": 0,
    "tokens": 0,
    "chars": 0,
    "last_elapsed_ms": 0,
    "processed": 0,
    "failed": 0,
    "started_at": None,
}
_stdout_lock = threading.Lock()
_event_callback = None
_last_gpu = {"queried": 0.0}

_HEARTBEAT_INTERVAL_SECS = 5.0
_heartbeat_thread = None
_heartbeat_stop = threading.Event()


def _heartbeat_loop():
    """Emit an id-less heartbeat every few seconds while an op is running.

    A single dense image can take minutes to decode; without a heartbeat the
    server (and the UI) only hears from us when the whole file finishes, which
    looks exactly like a hang.
    """
    while not _heartbeat_stop.wait(_HEARTBEAT_INTERVAL_SECS):
        started = _stats.get("op_started_at")
        if _stats.get("op") != "ocr" or not started:
            continue
        _emit(
            {
                "event": "heartbeat",
                "file": _stats.get("current_file", ""),
                "page": _stats.get("page", 0),
                "pages": _stats.get("pages", 0),
                "elapsed_ms": int((time.time() - started) * 1000),
            }
        )


class _noop_lock:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def heartbeat_start():
    global _heartbeat_thread
    _stats["op_started_at"] = time.time()
    _heartbeat_stop.clear()
    if _heartbeat_thread is None or not _heartbeat_thread.is_alive():
        _heartbeat_thread = threading.Thread(target=_heartbeat_loop, daemon=True)
        _heartbeat_thread.start()


def heartbeat_stop():
    _heartbeat_stop.set()
    _stats["op_started_at"] = None


def _emit(obj):
    """Write an id-less JSON event line to stdout (thread safe)."""
    if _event_callback is not None:
        _event_callback(obj)
        return
    with _stdout_lock:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def _apply_cuda_perf():
    """Enable the knobs that keep the GPU busy instead of waiting on CPU."""
    try:
        import torch

        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True
        # Input sizes vary between documents; benchmarking every shape can use
        # substantial temporary GPU memory and provides little benefit here.
        torch.backends.cudnn.benchmark = False
        torch.set_float32_matmul_precision("high")
        torch.backends.cuda.enable_flash_sdp(True)
        torch.backends.cuda.enable_math_sdp(True)
        torch.backends.cuda.enable_mem_efficient_sdp(True)
    except Exception:  # noqa: BLE001
        pass


def _gpu_info():
    """Return GPU utilization / memory / temperature (best effort, cached)."""
    now = time.time()
    if now - _last_gpu["queried"] < 1.0 and _last_gpu.get("data"):
        return _last_gpu["data"]
    info = {
        "name": "",
        "util": None,
        "mem_used": None,
        "mem_total": None,
        "temp": None,
        "cuda": False,
    }
    # Keep status polling outside of PyTorch: the API polls while CUDA model
    # loading runs in the worker, and querying CUDA concurrently is unsafe on
    # some Windows driver/runtime combinations.
    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if out.returncode == 0 and out.stdout.strip():
            parts = [p.strip() for p in out.stdout.strip().split(",")]
            if len(parts) >= 5:
                info["cuda"] = True
                info["name"] = parts[0]
                info["util"] = int(parts[1])
                info["mem_used"] = round(int(parts[2]) / 1024, 2)
                info["mem_total"] = round(int(parts[3]) / 1024, 2)
                info["temp"] = int(parts[4])
    except Exception:  # noqa: BLE001
        pass
    _last_gpu["queried"] = now
    _last_gpu["data"] = info
    return info


def _model_weights_present():
    if not os.path.isdir(MODEL_DIR):
        return False
    for name in os.listdir(MODEL_DIR):
        if name.endswith(".safetensors"):
            return True
    return False


def _weights_bin_path():
    return os.path.join(MODEL_DIR, "pytorch_model.bin")


def _convert_to_bin():
    """Convert the safetensors weights to a pytorch .bin file.

    On Windows with a small page file, transformers' safetensors loading
    (which memory-maps the weights) can fail with ERROR_COMMITMENT_LIMIT
    (os error 1455). Loading from a regular .bin checkpoint avoids that.
    """
    bin_path = _weights_bin_path()
    if os.path.exists(bin_path):
        return
    import safetensors.torch

    shards = [
        os.path.join(MODEL_DIR, name)
        for name in sorted(os.listdir(MODEL_DIR))
        if name.endswith(".safetensors")
    ]
    if not shards:
        raise RuntimeError("no .safetensors weights found in " + MODEL_DIR)
    state_dict = {}
    for shard in shards:
        state_dict.update(safetensors.torch.load_file(shard))
    import torch

    torch.save(state_dict, bin_path)


def _install_fast_crop_policy(model):
    """Skip local tile inference for smaller scans to improve throughput.

    The model still processes its 1024px global view. Larger scans keep the
    normal dynamic crop behavior, which helps preserve small-print detail.
    """
    if FAST_CROP_MAX_SIDE <= 0:
        return

    infer = getattr(model, "infer", None)
    infer_function = getattr(infer, "__func__", infer)
    model_globals = getattr(infer_function, "__globals__", {})
    preprocess = model_globals.get("dynamic_preprocess")
    if not callable(preprocess) or getattr(preprocess, "_fast_crop_policy", False):
        return

    def adaptive_preprocess(
        image, min_num=2, max_num=6, image_size=768, use_thumbnail=False
    ):
        if max(image.size) <= FAST_CROP_MAX_SIDE:
            return [], [1, 1]
        return preprocess(
            image,
            min_num=min_num,
            max_num=max_num,
            image_size=image_size,
            use_thumbnail=use_thumbnail,
        )

    adaptive_preprocess._fast_crop_policy = True
    model_globals["dynamic_preprocess"] = adaptive_preprocess


def _normalize_ocr2_model_config():
    """Correct the upstream OCR-2 config type to match its declared class."""
    config_path = os.path.join(MODEL_DIR, "config.json")
    try:
        with open(config_path, "r", encoding="utf-8") as config_file:
            config = json.load(config_file)
    except (OSError, json.JSONDecodeError):
        return

    auto_config = (config.get("auto_map") or {}).get("AutoConfig")
    if (
        auto_config != "modeling_deepseekocr2.DeepseekOCR2Config"
        or config.get("model_type") != "deepseek_vl_v2"
    ):
        return

    config["model_type"] = "DeepseekOCR2"
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=MODEL_DIR, delete=False
        ) as config_file:
            temp_path = config_file.name
            json.dump(config, config_file, ensure_ascii=False, indent=2)
            config_file.write("\n")
        os.replace(temp_path, config_path)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)


def _install_transformers_compatibility():
    """Adapt the model's legacy cache and Qwen2 calls to Transformers 4.46."""
    from transformers.cache_utils import Cache
    from transformers.models.qwen2.modeling_qwen2 import Qwen2Attention

    if not getattr(Cache, "_ocr_legacy_api_compat", False):
        # The OCR model still calls these deprecated names. Keep their old
        # semantics while routing them through the current cache API.
        Cache.seen_tokens = property(lambda cache: cache.get_seq_length())
        Cache.get_max_length = lambda cache: cache.get_max_cache_shape()
        Cache._ocr_legacy_api_compat = True

    if not getattr(Qwen2Attention.forward, "_ocr_rope_compat", False):
        original_forward = Qwen2Attention.forward

        def forward_with_position_embeddings(
            self,
            hidden_states,
            attention_mask=None,
            position_ids=None,
            past_key_value=None,
            output_attentions=False,
            use_cache=False,
            cache_position=None,
            position_embeddings=None,
        ):
            # Qwen2SdpaAttention's attention-output fallback drops this value
            # when calling its parent. Compute the same embeddings at the
            # Qwen2Attention boundary so that fallback never uses legacy logic.
            if position_embeddings is None and position_ids is not None:
                position_embeddings = self.rotary_emb(hidden_states, position_ids)
            return original_forward(
                self,
                hidden_states,
                attention_mask=attention_mask,
                position_ids=position_ids,
                past_key_value=past_key_value,
                output_attentions=output_attentions,
                use_cache=use_cache,
                cache_position=cache_position,
                position_embeddings=position_embeddings,
            )

        forward_with_position_embeddings._ocr_rope_compat = True
        Qwen2Attention.forward = forward_with_position_embeddings


def _install_greedy_generation_compatibility(model):
    """Drop temperature when greedy decoding ignores it."""
    if getattr(model, "_ocr_greedy_generation_compat", False):
        return

    original_generate = model.generate

    def generate_without_unused_temperature(*args, **kwargs):
        generation_config = kwargs.get("generation_config")
        do_sample = kwargs.get("do_sample")
        if do_sample is None:
            do_sample = getattr(
                generation_config,
                "do_sample",
                getattr(model.generation_config, "do_sample", False),
            )
        if do_sample is False:
            kwargs.pop("temperature", None)
        return original_generate(*args, **kwargs)

    model.generate = generate_without_unused_temperature
    model._ocr_greedy_generation_compat = True


def load_model():
    global _model, _tokenizer, _load_error, _load_started_at, _load_done_at, _load_phase
    if _model is not None:
        return
    if _load_error is not None:
        raise _load_error
    if _load_started_at is None:
        _load_started_at = time.time()
        _load_phase = "checking"
        _emit({"event": "load", "phase": "start", "modelDir": MODEL_DIR})
    try:
        if not _model_weights_present():
            raise RuntimeError(
                "MODEL_WEIGHTS_MISSING: DeepSeek-OCR-2 weights were not found in "
                + MODEL_DIR
                + ". Run: .\\install-deepseek-ocr2.ps1 -DownloadModel"
            )
        _load_phase = "ram"
        _emit({"event": "load", "phase": "ram"})
        os.environ["CUDA_VISIBLE_DEVICES"] = "0"
        _apply_cuda_perf()
        import torch
        from transformers import AutoModel, AutoTokenizer

        _normalize_ocr2_model_config()
        _install_transformers_compatibility()
        _convert_to_bin()
        _tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
        _model = AutoModel.from_pretrained(
            MODEL_DIR,
            _attn_implementation="sdpa",
            trust_remote_code=True,
            use_safetensors=False,
            torch_dtype=torch.bfloat16,
        )
        _load_phase = "gpu"
        _emit({"event": "load", "phase": "gpu"})
        _model = _model.eval().to("cuda")
        _install_greedy_generation_compatibility(_model)
        _install_fast_crop_policy(_model)
        # Optional warmup is disabled by default because it adds a large extra
        # CUDA allocation during startup. Enable it with DEEPSEEK_OCR_WARMUP=1.
        if os.environ.get("DEEPSEEK_OCR_WARMUP", "0").lower() in ("1", "true", "yes"):
            _load_phase = "warmup"
            _emit({"event": "load", "phase": "warmup"})
            try:
                _warmup()
            except Exception:  # noqa: BLE001
                pass
        _load_done_at = time.time()
        _load_phase = "ready"
        _emit(
            {
                "event": "load",
                "phase": "done",
                "seconds": round(_load_done_at - _load_started_at, 1),
            }
        )
    except Exception as exc:  # noqa: BLE001
        _load_error = exc
        _load_phase = "error"
        _emit({"event": "load", "phase": "error", "error": str(exc)})
        raise


def _warmup():
    import torch

    with torch.inference_mode():
        sample = torch.randn(1, 3, 1024, 1024, dtype=next(_model.parameters()).dtype, device="cuda")
        feats = _model.model.sam_model(sample)
        _model.model.qwen2_model(feats)


def _set_stats(**kw):
    _stats.update(kw)


def _ocr_one_image(image_path, out_dir, note=None):
    """OCR a single image, returning (markdown text, token_count)."""
    global _model, _tokenizer
    t0 = time.time()
    _model.infer(
        _tokenizer,
        prompt=PROMPT,
        image_file=image_path,
        output_path=out_dir,
        base_size=BASE_SIZE,
        image_size=IMAGE_SIZE,
        crop_mode=True,
        save_results=True,
    )
    result_file = os.path.join(out_dir, "result.mmd")
    if not os.path.exists(result_file):
        raise RuntimeError("OCR produced no output (result.mmd missing)")
    with open(result_file, "r", encoding="utf-8") as fh:
        text = fh.read()
    tokens = 0
    try:
        tokens = len(_tokenizer.encode(text, add_special_tokens=False))
    except Exception:  # noqa: BLE001
        pass
    elapsed = int((time.time() - t0) * 1000)
    _set_stats(last_elapsed_ms=elapsed, chars=len(text), tokens=tokens)
    return text, tokens, elapsed


def ocr_file(file_path, progress=True, page_number=None):
    ext = os.path.splitext(file_path)[1].lower()
    if page_number is not None:
        if ext != ".pdf":
            raise RuntimeError("single-page OCR requires a PDF")
        import fitz

        with fitz.open(file_path) as document:
            if not 1 <= int(page_number) <= document.page_count:
                raise RuntimeError(f"page-number-out-of-range:{document.page_count}")
    load_model()
    tmp_root = tempfile.mkdtemp(prefix="dsocr_")
    try:
        if ext == ".pdf":
            return _ocr_pdf(file_path, tmp_root, progress, page_number)
        if ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
            text, tokens, elapsed = _ocr_one_image(file_path, tmp_root)
            if progress:
                _set_stats(page=1, pages=1)
                _emit(
                    {
                        "event": "progress",
                        "file": os.path.basename(file_path),
                        "page": 1,
                        "pages": 1,
                        "elapsed_ms": elapsed,
                        "tokens": tokens,
                    }
                )
            return {"text": text, "pages": 1, "tokens": tokens, "elapsed_ms": elapsed}
        raise RuntimeError("unsupported file type: " + (ext or "unknown"))
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def _ocr_pdf(pdf_path, tmp_root, progress, page_number=None):
    import fitz  # PyMuPDF

    pages_dir = os.path.join(tmp_root, "pages")
    os.makedirs(pages_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    parts = []
    page_count = doc.page_count
    if page_number is not None and not 1 <= int(page_number) <= page_count:
        doc.close()
        raise RuntimeError(f"page-number-out-of-range:{page_count}")
    total_tokens = 0
    total_ms = 0
    try:
        page_indexes = (
            [int(page_number) - 1] if page_number is not None else range(page_count)
        )
        for i in page_indexes:
            page = doc[i]
            pix = page.get_pixmap(matrix=fitz.Matrix(PDF_RENDER_SCALE, PDF_RENDER_SCALE))
            png = os.path.join(pages_dir, f"page_{i:04d}.png")
            pix.save(png)
            out_dir = os.path.join(tmp_root, f"out_{i:04d}")
            os.makedirs(out_dir, exist_ok=True)
            text, tokens, elapsed = _ocr_one_image(png, out_dir)
            text = text.strip()
            parts.append(text)
            total_tokens += tokens
            total_ms += elapsed
            if progress:
                _set_stats(page=i + 1, pages=page_count)
                _emit(
                    {
                        "event": "progress",
                        "file": os.path.basename(pdf_path),
                        "page": i + 1,
                        "pages": page_count,
                        "elapsed_ms": elapsed,
                        "tokens": tokens,
                    }
                )
            sys.stderr.write(f"page {i + 1}/{page_count} done ({elapsed}ms, {tokens} tok)\n")
            sys.stderr.flush()
    finally:
        doc.close()
    return {
        "text": "\n\n---\n\n".join(parts),
        "pages": page_count,
        "page_number": int(page_number) if page_number is not None else None,
        "tokens": total_tokens,
        "elapsed_ms": total_ms,
    }


def handle(req):
    op = req.get("op")
    if op == "ping":
        return {"ok": True, "loaded": _load_phase == "ready", "modelDir": MODEL_DIR}
    if op == "status":
        info = _gpu_info()
        return {
            "ok": True,
            "loaded": _load_phase == "ready",
            "loading": _load_started_at is not None and _load_phase != "ready" and _load_error is None,
            "loadPhase": _load_phase,
            "loadError": str(_load_error) if _load_error else None,
            "loadSeconds": round((_load_done_at or time.time()) - _load_started_at, 1)
            if _load_started_at
            else 0,
            "gpu": info,
            "stats": dict(_stats),
        }
    if op == "ocr":
        file_path = req.get("file")
        if not file_path or not os.path.isfile(file_path):
            return {"ok": False, "error": "file not found: " + str(file_path)}
        page_number = req.get("page_number")
        _set_stats(op="ocr", current_file=os.path.basename(file_path), page=0, pages=0, tokens=0, chars=0)
        heartbeat_start()
        try:
            result = ocr_file(file_path, page_number=page_number)
        finally:
            heartbeat_stop()
        _set_stats(op="idle", current_file="")
        return {"ok": True, **result}
    return {"ok": False, "error": "unknown op: " + str(op)}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = {"id": req.get("id")}
        try:
            out = handle(req)
            resp.update(out)
        except Exception as exc:  # noqa: BLE001
            resp.update({"ok": False, "error": str(exc)})
        with _stdout_lock:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
