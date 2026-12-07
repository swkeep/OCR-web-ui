export function createUploadActions(ctx) {
  const {
    ALLOWED_EXT, MAX_FILE_MB, MAX_CHUNK_BYTES, MAX_CHUNK_FILES, projectFiles,
    selectedFiles, dragActive, showToast, t, faNum, dupCount, uploading, uploadPct,
    currentProject, runGoogle, loadProjectFiles,
  } = ctx;
  function mimeFromExt(ext) {
    return (
      {
        jpg: "image/jpeg",
        jpeg: "image/jpeg",
        png: "image/png",
        pdf: "application/pdf",
      }[ext] || "application/octet-stream"
    );
  }

  async function sha256Hex(file) {
    const subtle = globalThis.crypto && crypto.subtle ? crypto.subtle : null;
    if (!subtle) {
      // jsdom/tests fallback: deterministic pseudo-hash from name+size
      const s = file.name + ":" + (file.size || 0);
      let h = 0;
      for (let i = 0; i < s.length; i++) {
        h = ((h << 5) - h + s.charCodeAt(i)) | 0;
      }
      return "fake" + (h >>> 0).toString(16) + (file.size || 0).toString(16);
    }
    const buf = await file.arrayBuffer();
    const digest = await subtle.digest("SHA-256", buf);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }

  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",")[1] || "");
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }

  function onInput(e) {
    addFiles(e.target.files);
    e.target.value = "";
  }

  function onDrop(e) {
    dragActive.value = false;
    addFiles(e.dataTransfer.files);
  }

  async function addFiles(fileList) {
    const list = Array.from(fileList || []);
    const existingHashes = new Set(projectFiles.value.map((f) => f.hash));
    for (const file of list) {
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      const okExt = ALLOWED_EXT.includes(ext);
      const okSize = file.size <= MAX_FILE_MB * 1024 * 1024;
      const ok = okExt && okSize;

      const entry = {
        name: file.name,
        size: file.size,
        mime: mimeFromExt(ext),
        status: ok ? "ok" : "error",
        error: !okExt ? "unsupportedFormat" : !okSize ? "tooLarge" : null,
        base64: "",
        hash: "",
        preview: null,
        dup: false,
      };

      if (ok) {
        try {
          entry.hash = await sha256Hex(file);
          entry.dup = existingHashes.has(entry.hash);
          entry.base64 = await fileToBase64(file);
          if (
            file.type.startsWith("image/") &&
            typeof URL.createObjectURL === "function"
          ) {
            entry.preview = URL.createObjectURL(file);
          }
        } catch (e) {
          entry.status = "error";
          entry.error = "readFailed";
        }
      }
      selectedFiles.value.push(entry);
    }
    if (list.length)
      showToast(
        t("runtime.filesAdded", { count: faNum(list.length) }),
        "success",
      );
  }

  function removeSelected(idx) {
    const f = selectedFiles.value[idx];
    if (f && f.preview) URL.revokeObjectURL(f.preview);
    selectedFiles.value.splice(idx, 1);
  }
  function chunkFiles(list) {
    const chunks = [];
    let cur = [];
    let curIdx = [];
    let curSize = 0;
    for (let i = 0; i < list.length; i++) {
      const f = list[i];
      const sz = f.base64.length;
      if (
        cur.length &&
        (curSize + sz > MAX_CHUNK_BYTES || cur.length >= MAX_CHUNK_FILES)
      ) {
        chunks.push({ files: cur, indices: curIdx });
        cur = [];
        curIdx = [];
        curSize = 0;
      }
      cur.push({
        name: f.name,
        mime: f.mime,
        data: f.base64,
        hash: f.hash,
        size: f.size,
      });
      curIdx.push(i);
      curSize += sz;
    }
    if (cur.length) chunks.push({ files: cur, indices: curIdx });
    return chunks;
  }

  async function startUpload() {
    const uploadList = selectedFiles.value.filter(
      (f) => f.status === "ok" && !f.dup,
    );
    if (!uploadList.length) {
      showToast(t("m105"), "warn");
      return;
    }
    uploading.value = true;
    uploadPct.value = 0;
    uploadList.forEach((f) => (f.uploadState = "pending"));

    const chunks = chunkFiles(uploadList);
    let done = 0;
    let next = 0;
    let storedTotal = 0;
    let skippedTotal = dupCount.value;
    let failedTotal = 0;
    const total = uploadList.length;

    const CONCURRENCY = 3;
    async function worker() {
      while (next < chunks.length) {
        const idx = next++;
        const chunk = chunks[idx];
        chunk.indices.forEach((i) => (uploadList[i].uploadState = "sending"));
        try {
          const res = await runGoogle(
            "uploadToProject",
            currentProject.value.id,
            chunk.files,
          );
          done += chunk.files.length;
          storedTotal += (res.stored || []).length;
          skippedTotal += (res.skipped || []).length;
          failedTotal += (res.failed || []).length;
          chunk.indices.forEach((i) => (uploadList[i].uploadState = "sent"));
        } catch (e) {
          console.warn("chunk upload failed", e);
          chunk.indices.forEach((i) => (uploadList[i].uploadState = "error"));
          failedTotal += chunk.files.length;
        }
        uploadPct.value = Math.round((done / total) * 100);
      }
    }
    const workers = [];
    for (let i = 0; i < Math.min(CONCURRENCY, chunks.length); i++)
      workers.push(worker());
    await Promise.all(workers);

    uploading.value = false;
    selectedFiles.value = [];
    await loadProjectFiles();
    showToast(
      t("runtime.uploadSummary", {
        uploaded: faNum(storedTotal),
        skipped: faNum(skippedTotal),
        failed: faNum(failedTotal),
      }),
      failedTotal ? "warn" : "success",
    );
  }

  return { onInput, onDrop, removeSelected, startUpload };
}
