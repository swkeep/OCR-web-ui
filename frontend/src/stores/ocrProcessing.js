import { onBeforeUnmount } from "vue";

export function createProcessingActions(ctx) {
  const {
    t, faNum, showToast, runGoogle, openStateSocket, genRunId, runId, polling, pollDown,
    progressItems, progressCard, overall, decisionPending,
    isRunning, runControlBusy, uploading, currentStep, elapsedFinal, formattedElapsed, downloadUrl,
    lastResult, showDownloadModal, failedCount, projectFiles, currentProject,
    hasReadyToMerge, retrying, retryMessage,
    singlePageDialogOpen, singlePageTarget, singlePageNumber, singlePageSubmitting,
    startTime, elapsedMs,
  } = ctx;
  let timer = null;
  let stateSocket = null;
  let reconnectTimer = null;
  let pollActive = false;
  let reconnectAttempts = 0;
  function startTimer() {
    startTime.value = Date.now();
    elapsedMs.value = 0;
    clearInterval(timer);
    timer = setInterval(() => {
      if (startTime.value) elapsedMs.value = Date.now() - startTime.value;
    }, 1000);
  }

  function stopTimer() {
    clearInterval(timer);
    timer = null;
  }

  function scrollToProgress() {
    setTimeout(() => {
      if (
        progressCard.value &&
        typeof progressCard.value.scrollIntoView === "function"
      ) {
        progressCard.value.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      }
    }, 50);
  }

  function stopPolling() {
    pollActive = false;
    polling.value = false;
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
    const socket = stateSocket;
    stateSocket = null;
    if (socket && socket.readyState < WebSocket.CLOSING) {
      socket.close(1000, "status subscription stopped");
    }
  }

  function applyState(state) {
    if (
      runId.value &&
      (!state || !state.runId || state.runId !== runId.value)
    ) {
      return true;
    }
    reconnectAttempts = 0;
    pollDown.value = false;
    if (state && state.files) {
      progressItems.value = state.files;
    }
    Object.assign(overall, state || {});

    if (overall.phase === "decision") {
      stopPolling();
      decisionPending.value = true;
      return true;
    }

    if (overall.done) {
      stopPolling();
      stopTimer();
      isRunning.value = false;
      uploading.value = false;
      decisionPending.value = false;
      currentStep.value = 3;
      elapsedFinal.value = formattedElapsed.value;
      if (overall.status === "success") {
        progressItems.value = progressItems.value.map((i) => ({
          ...i,
          progress: true,
        }));
      }

      if (overall.status === "success" && overall.result) {
        downloadUrl.value = overall.result;
        if (!overall.singlePage) {
          lastResult.value = { url: overall.result, at: Date.now() };
        }
        setTimeout(() => {
          showDownloadModal.value = true;
        }, 350);
        if (failedCount.value > 0) {
          showToast(
            t("runtime.processingFinishedWithFailures", {
              count: faNum(failedCount.value),
            }),
            "warn",
          );
        } else {
          showToast(t("m107"), "success");
        }
      } else if (overall.status === "stopped") {
        currentStep.value = 2;
        showToast(t("runtime.processingCancelled"), "info");
      } else {
        const pageRange = overall.singlePage
          ? String(overall.error || "").match(/^page-number-out-of-range:(\d+)$/)
          : null;
        if (pageRange) {
          overall.singlePageTotal = Number(pageRange[1]);
          showToast(
            t("runtime.pageOutOfRange", {
              total: faNum(overall.singlePageTotal),
            }),
            "error",
          );
          return true;
        }
        const errMsgs = {
          "wrong-project-id": "m151",
          "no-uploaded-files": "m152",
          "no-ocr-files": "m153",
        };
        const reason = t(errMsgs[overall.error] || "m108");
        currentStep.value = 2;
        showToast(reason, "error");
      }
    }
    return true;
  }

  function scheduleReconnect() {
    if (!pollActive || reconnectTimer) return;
    reconnectAttempts += 1;
    polling.value = false;
    pollDown.value = reconnectAttempts >= 3;
    const delay = Math.min(15000, 1000 * 2 ** Math.min(reconnectAttempts - 1, 4));
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      connectStateSocket();
    }, delay);
  }

  function connectStateSocket() {
    if (!pollActive) return;
    try {
      const socket = openStateSocket();
      stateSocket = socket;
      socket.onopen = () => {
        if (socket === stateSocket) polling.value = true;
      };
      socket.onmessage = (event) => {
        if (socket !== stateSocket) return;
        try {
          applyState(JSON.parse(event.data));
        } catch (e) {
          console.warn("invalid state websocket message", e);
          socket.close();
        }
      };
      socket.onerror = () => socket.close();
      socket.onclose = () => {
        if (stateSocket !== socket) return;
        stateSocket = null;
        polling.value = false;
        if (pollActive && !overall.done && overall.phase !== "decision") {
          scheduleReconnect();
        }
      };
    } catch (e) {
      console.warn("state websocket connection failed", e);
      scheduleReconnect();
    }
  }

  function startPolling() {
    stopPolling();
    pollActive = true;
    reconnectAttempts = 0;
    pollDown.value = false;
    connectStateSocket();
  }

  async function processProjectNow() {
    if (isRunning.value || uploading.value) return;
    if (!currentProject.value || !projectFiles.value.length) return;
    runId.value = genRunId();
    isRunning.value = true;
    currentStep.value = 3;
    const totalFiles = projectFiles.value.length;
    const doneFiles = projectFiles.value.filter((f) => f && f.processed).length;
    progressItems.value = projectFiles.value.map((f) => ({
      name: f.name,
      progress: !!f.processed,
      fileSizeMB: (f.size / (1024 * 1024)).toFixed(2),
      reused: !!f.processed,
      error: null,
    }));
    Object.assign(overall, {
      total: totalFiles,
      ocrDone: doneFiles,
      combineTotal: 0,
      combineDone: 0,
      percent: totalFiles
        ? Math.min(100, Math.round((doneFiles / totalFiles) * 60))
        : 0,
      phase: "ocr",
      status: "running",
      done: false,
      error: "",
      failed: [],
      mergeFailed: [],
      failedDocs: [],
      singlePage: false,
      singlePageNumber: 0,
      singlePageTotal: 0,
      singleFile: false,
    });
    startTimer();
    scrollToProgress();
    showToast(t("m106"), "success");

    try {
      // Fire-and-forget: processProject runs the first OCR batch
      // synchronously (up to ~4 min), so don't block polling on it.
      runGoogle("processProject", currentProject.value.id, runId.value).catch(
        (e) => {
          console.error("processProject error", e);
          stopTimer();
          isRunning.value = false;
          stopPolling();
          showToast(t("m154"), "error");
        },
      );
      startPolling();
    } catch (e) {
      console.error("processProject error", e);
      stopTimer();
      isRunning.value = false;
      showToast(t("m154"), "error");
    }
  }

  async function processSingleFile(file) {
    if (isRunning.value || uploading.value || !currentProject.value || !file) return;

    runId.value = genRunId();
    isRunning.value = true;
    decisionPending.value = false;
    currentStep.value = 3;
    downloadUrl.value = null;
    showDownloadModal.value = false;
    progressItems.value = [{
      name: file.name,
      progress: false,
      fileSizeMB: (file.size / (1024 * 1024)).toFixed(2),
      reused: false,
      error: null,
    }];
    Object.assign(overall, {
      total: 1,
      ocrDone: 0,
      combineTotal: 0,
      combineDone: 0,
      percent: 0,
      phase: "ocr",
      status: "running",
      done: false,
      error: "",
      failed: [],
      mergeFailed: [],
      failedDocs: [],
      lastFile: file.name,
      lastPage: 0,
      lastPages: 0,
      lastTokens: 0,
      lastElapsedMs: 0,
      singlePage: false,
      singlePageNumber: 0,
      singlePageTotal: 0,
      singleFile: true,
    });
    startTimer();
    scrollToProgress();

    try {
      const result = await runGoogle(
        "processSingleFile",
        currentProject.value.id,
        file.id,
        runId.value,
      );
      if (result && result.status === "started") {
        startPolling();
        return;
      }

      const reasons = {
        busy: "runtime.fileOcrBusy",
        "file-not-found": "runtime.fileOcrStartFailed",
        "wrong-project-id": "runtime.fileOcrStartFailed",
        "unsupported-file-type": "runtime.fileOcrStartFailed",
      };
      stopTimer();
      isRunning.value = false;
      decisionPending.value = false;
      overall.phase = "idle";
      overall.status = "idle";
      overall.done = false;
      showToast(t(reasons[result?.reason] || "runtime.fileOcrStartFailed"), "error");
    } catch (error) {
      console.error("single-file OCR error", error);
      stopTimer();
      isRunning.value = false;
      decisionPending.value = false;
      overall.phase = "idle";
      overall.status = "idle";
      overall.done = false;
      showToast(t("runtime.fileOcrStartFailed"), "error");
    }
  }

  async function mergeNow() {
    if (uploading.value || (isRunning.value && !decisionPending.value)) return;
    if (!currentProject.value || !hasReadyToMerge.value) return;
    runId.value = genRunId();
    isRunning.value = true;
    decisionPending.value = false;
    currentStep.value = 3;
    progressItems.value = [];
    Object.assign(overall, {
      total: 0,
      ocrDone: 0,
      combineTotal: 0,
      combineDone: 0,
      percent: 0,
      phase: "combine",
      status: "running",
      done: false,
      error: "",
      failed: [],
      mergeFailed: [],
      failedDocs: [],
      singlePage: false,
      singlePageNumber: 0,
      singlePageTotal: 0,
      singleFile: false,
    });
    startTimer();
    scrollToProgress();

    try {
      const res = await runGoogle(
        "mergeReadyFiles",
        currentProject.value.id,
        runId.value,
      );
      if (res && res.status !== "started") {
        showToast(
          res.reason === "no-ready-files"
            ? t("m109")
            : t("m155"),
          "error",
        );
        stopTimer();
        isRunning.value = false;
        return;
      }
      startPolling();
    } catch (e) {
      console.error("mergeReadyFiles error", e);
      stopTimer();
      isRunning.value = false;
      stopPolling();
      showToast(t("m155"), "error");
    }
  }

  function openSinglePageDialog(file) {
    if (
      isRunning.value ||
      uploading.value ||
      !file ||
      !String(file.name || "").toLowerCase().endsWith(".pdf")
    ) return;
    singlePageTarget.value = file;
    singlePageNumber.value = 1;
    singlePageDialogOpen.value = true;
  }

  function closeSinglePageDialog() {
    if (singlePageSubmitting.value) return;
    singlePageDialogOpen.value = false;
    singlePageTarget.value = null;
  }

  async function ocrSinglePage() {
    const file = singlePageTarget.value;
    const pageNumber = Number(singlePageNumber.value);
    if (!file || !Number.isInteger(pageNumber) || pageNumber < 1) return;
    if (isRunning.value || uploading.value || singlePageSubmitting.value) return;

    singlePageSubmitting.value = true;
    runId.value = genRunId();
    isRunning.value = true;
    decisionPending.value = false;
    currentStep.value = 3;
    downloadUrl.value = null;
    showDownloadModal.value = false;
    progressItems.value = [{
      name: file.name + " — " + t("runtime.pageNumber", { page: faNum(pageNumber) }),
      progress: false,
      fileSizeMB: "",
      reused: false,
      error: null,
    }];
    Object.assign(overall, {
      total: 1,
      ocrDone: 0,
      combineTotal: 0,
      combineDone: 0,
      percent: 0,
      phase: "ocr",
      status: "running",
      done: false,
      error: "",
      failed: [],
      mergeFailed: [],
      failedDocs: [],
      lastFile: file.name,
      lastPage: 0,
      lastPages: 0,
      lastTokens: 0,
      lastElapsedMs: 0,
      singlePage: true,
      singlePageNumber: pageNumber,
      singlePageTotal: 0,
      singleFile: false,
    });
    startTimer();
    scrollToProgress();
    try {
      const result = await runGoogle(
        "ocrSinglePage",
        currentProject.value.id,
        file.id,
        pageNumber,
        runId.value,
      );
      if (result && result.status === "started") {
        singlePageDialogOpen.value = false;
        singlePageTarget.value = null;
        startPolling();
        return;
      }

      const reasons = {
        busy: "runtime.pageOcrBusy",
        "pdf-required": "runtime.pageOcrPdfRequired",
        "invalid-page-number": "runtime.pageOcrInvalid",
        "file-not-found": "runtime.pageOcrStartFailed",
        "wrong-project-id": "runtime.pageOcrStartFailed",
      };
      showToast(t(reasons[result?.reason] || "runtime.pageOcrStartFailed"), "error");
      isRunning.value = false;
      stopTimer();
    } catch (error) {
      console.error("single-page OCR error", error);
      showToast(t("runtime.pageOcrStartFailed"), "error");
      isRunning.value = false;
      stopTimer();
    } finally {
      singlePageSubmitting.value = false;
    }
  }

  async function retryFailed() {
    if (retrying.value) return;
    retrying.value = true;
    retryMessage.value = null;
    try {
      const res = await runGoogle("retryFailedFiles");
      if (res && res.status === "started") {
        Object.assign(overall, { phase: "ocr", status: "running", done: false });
        isRunning.value = true;
        decisionPending.value = false;
        currentStep.value = 3;
        startTimer();
        startPolling();
        return;
      }
      if (res && res.status === "success") {
        retryMessage.value = {
          key: "runtime.retrySuccess",
          params: { count: faNum(res.retried.length) },
        };
        if (res.remainingFailed === 0) {
          currentStep.value = 3;
          downloadUrl.value = overall.result;
          setTimeout(() => {
            showDownloadModal.value = true;
          }, 350);
          showToast(t("m110"), "success");
        } else {
          showToast(t("m111"), "warn");
        }
      } else {
        retryMessage.value = { key: "m156" };
        showToast(t("m157"), "error");
      }
    } catch (e) {
      console.error("retry error", e);
      retryMessage.value = { key: "m158" };
      showToast(t("m159"), "error");
    } finally {
      retrying.value = false;
    }
  }

  async function resolveDecision(action) {
    decisionPending.value = false;
    try {
      await runGoogle("resolveFailures", action);
      startPolling();
    } catch (e) {
      console.error("resolveFailures error", e);
      decisionPending.value = true;
      showToast(t("m160"), "error");
    }
  }

  async function pauseProcess() {
    if (!isRunning.value || runControlBusy.value || overall.done) return;
    runControlBusy.value = true;
    try {
      const result = await runGoogle("pauseProcess");
      if (result && ["pausing", "paused"].includes(result.status)) {
        overall.status = result.status;
      } else {
        showToast(t("runtime.runControlFailed"), "error");
      }
    } catch (e) {
      console.error("pause process error", e);
      showToast(t("runtime.runControlFailed"), "error");
    } finally {
      runControlBusy.value = false;
    }
  }

  async function resumeProcess() {
    if (!isRunning.value || runControlBusy.value || overall.done) return;
    runControlBusy.value = true;
    try {
      const result = await runGoogle("resumeProcess");
      if (result && result.status === "running") {
        overall.status = "running";
      } else {
        showToast(t("runtime.runControlFailed"), "error");
      }
    } catch (e) {
      console.error("resume process error", e);
      showToast(t("runtime.runControlFailed"), "error");
    } finally {
      runControlBusy.value = false;
    }
  }

  async function cancelProcess() {
    if (!isRunning.value || runControlBusy.value || overall.done) return;
    runControlBusy.value = true;
    try {
      const result = await runGoogle("stopProcess");
      if (result && result.status === "cancelling") {
        overall.status = "cancelling";
      } else if (result && result.status === "stopped") {
        Object.assign(overall, { phase: "stopped", status: "stopped", done: true });
        stopPolling();
        stopTimer();
        isRunning.value = false;
        decisionPending.value = false;
        elapsedFinal.value = formattedElapsed.value;
        currentStep.value = 2;
        showToast(t("runtime.processingCancelled"), "info");
      } else {
        showToast(t("runtime.runControlFailed"), "error");
      }
    } catch (e) {
      console.error("cancel process error", e);
      showToast(t("runtime.runControlFailed"), "error");
    } finally {
      runControlBusy.value = false;
    }
  }
  function closeDownloadModal() {
    showDownloadModal.value = false;
  }

  function openDownloadModal() {
    showDownloadModal.value = true;
  }

  async function copyLink() {
    if (!downloadUrl.value) return;
    try {
      await navigator.clipboard.writeText(downloadUrl.value);
      showToast(t("m112"), "success");
    } catch (e) {
      showToast(t("m113"), "error");
    }
  }

  function handleBeforeUnload(e) {
    if (isRunning.value || uploading.value) {
      e.preventDefault();
      e.returnValue = "";
    }
  }
  window.addEventListener("beforeunload", handleBeforeUnload);

  onBeforeUnmount(() => {
    stopPolling();
    stopTimer();
    window.removeEventListener("beforeunload", handleBeforeUnload);
  });

  return {
    lifecycle: { stopTimer, stopPolling },
    actions: {
      processProjectNow, processSingleFile, mergeNow, retryFailed, resolveDecision,
      openSinglePageDialog, closeSinglePageDialog, ocrSinglePage,
      pauseProcess, resumeProcess, cancelProcess,
      closeDownloadModal, openDownloadModal, copyLink,
    },
  };
}
