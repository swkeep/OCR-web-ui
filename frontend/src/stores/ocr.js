import { computed, reactive, ref, watch } from "vue";
import { defineStore } from "pinia";
import { i18n } from "../i18n";
import { useLocaleStore } from "./locale";
import { createProjectActions } from "./ocrProjects";
import { createUploadActions } from "./ocrUploads";
import { createProcessingActions } from "./ocrProcessing";
import { createOcrServices } from "./ocrServices";

export const useOcrStore = defineStore("ocr", () => {
  const localeStore = useLocaleStore();
  const uiLocale = computed(() => localeStore.locale);
  const t = (key, params) => i18n.global.t(`ui.${key}`, params);

  const MAX_FILE_MB = 25; // per-file cap (safe under the ~50MB request limit)
  const MAX_CHUNK_BYTES = 28 * 1024 * 1024; // chunk uploads so total can exceed 50MB per run
  const MAX_CHUNK_FILES = 6; // also cap files per chunk so large batches show steady progress
  const ALLOWED_EXT = ["jpg", "jpeg", "png", "pdf"];

  const view = ref("projects"); // 'projects' | 'project'
  const projects = ref([]);
  const currentProject = ref(null);
  const projectFiles = ref([]);
  const registryHashes = ref([]);
  const lastResult = ref(null);
  const loadingProjects = ref(false);
  const loadingFiles = ref(false);
  const refreshing = ref(false);
  const projectDialogOpen = ref(false);
  const projectDialogMode = ref("create");
  const projectDialogName = ref("");
  const projectDialogTarget = ref(null);
  const projectDialogSaving = ref(false);
  const projectDialogError = ref("");
  const singlePageDialogOpen = ref(false);
  const singlePageTarget = ref(null);
  const singlePageNumber = ref(1);
  const singlePageSubmitting = ref(false);

  // search + pagination (client-side; data is already in memory)
  const projectQuery = ref("");
  const projectPage = ref(1);
  const projectPageSize = 6;
  const fileQuery = ref("");
  const filePage = ref(1);
  const filePageSize = 6;

  const filteredProjects = computed(() => {
    const q = projectQuery.value.trim().toLowerCase();
    if (!q) return projects.value;
    return projects.value.filter((p) =>
      (p.name || "").toLowerCase().includes(q),
    );
  });
  const projectPageCount = computed(() =>
    Math.max(1, Math.ceil(filteredProjects.value.length / projectPageSize)),
  );
  const visibleProjects = computed(() => {
    const start = (projectPage.value - 1) * projectPageSize;
    return filteredProjects.value.slice(start, start + projectPageSize);
  });

  const filteredFiles = computed(() => {
    const q = fileQuery.value.trim().toLowerCase();
    if (!q) return projectFiles.value;
    return projectFiles.value.filter((f) =>
      (f.name || "").toLowerCase().includes(q),
    );
  });
  const filePageCount = computed(() =>
    Math.max(1, Math.ceil(filteredFiles.value.length / filePageSize)),
  );
  const visibleFiles = computed(() => {
    const start = (filePage.value - 1) * filePageSize;
    return filteredFiles.value.slice(start, start + filePageSize);
  });

  watch(projectQuery, () => {
    projectPage.value = 1;
  });
  watch(projectPageCount, (c) => {
    if (projectPage.value > c) projectPage.value = c;
  });
  watch(fileQuery, () => {
    filePage.value = 1;
  });
  watch(filePageCount, (c) => {
    if (filePage.value > c) filePage.value = c;
  });

  const isRunning = ref(false);
  const runControlBusy = ref(false);
  const runId = ref(null);
  const progressItems = ref([]);

  const overall = reactive({
    total: 0,
    ocrDone: 0,
    combineTotal: 0,
    combineDone: 0,
    percent: 0,
    phase: "idle",
    status: "idle",
    done: false,
    error: "",
    failed: [],
    mergeFailed: [],
    failedDocs: [],
    gpu: null,
    workerLoaded: false,
    workerLoading: false,
    workerLoadSeconds: 0,
    workerLoadPhase: "idle",
    workerLoadError: null,
    workerStats: null,
    workerEvent: null,
    lastFile: "",
    lastPage: 0,
    lastPages: 0,
    lastTokens: 0,
    lastElapsedMs: 0,
    singlePage: false,
    singlePageNumber: 0,
    singlePageTotal: 0,
    singleFile: false,
  });

  const downloadUrl = ref(null);
  const showDownloadModal = ref(false);
  const currentStep = ref(1);

  const startTime = ref(null);
  const elapsedMs = ref(0);
  const elapsedFinal = ref("");

  const fileInput = ref(null);
  const progressCard = ref(null);
  const dragActive = ref(false);
  const selectedFiles = ref([]);
  const uploading = ref(false);
  const uploadPct = ref(0);

  const retrying = ref(false);
  const retryMessage = ref(null);
  const decisionPending = ref(false);
  const pollDown = ref(false);
  const polling = ref(false);

  const steps = computed(() => [
    t("m083"),
    t("m084"),
    t("m085"),
  ]);
  const faNum = (n) => {
    if (n === null || n === undefined)
      n = 0;
    return new Intl.NumberFormat(
      uiLocale.value === "fa" ? "fa-IR" : "en-US",
    ).format(n);
  };

  const mb = (bytes) => (bytes / 1048576).toFixed(1);

  function fileErrorText(file) {
    if (!file?.error) return "";
    if (file.error === "unsupportedFormat") return t("m145");
    if (file.error === "tooLarge")
      return t("runtime.fileTooLarge", { max: MAX_FILE_MB });
    if (file.error === "readFailed") return t("m147");
    return t("m089");
  }

  const fmtDate = (ms) => {
    if (!ms) return "—";
    try {
      return new Date(ms).toLocaleDateString(
        uiLocale.value === "fa" ? "fa-IR" : "en-US",
      );
    } catch (e) {
      return new Date(ms).toLocaleDateString();
    }
  };

  const shortHash = (h) =>
    h && h.length > 10 ? h.slice(0, 10) + "…" : h || "—";

  const inRegistry = (hash) => !!hash && registryHashes.value.includes(hash);

  // Unique id per run so early polls can ignore stale server state.
  function genRunId() {
    return Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
  }

  function friendlyError(msg) {
    const m = String(msg || "").toLowerCase();
    if (!m) return t("m089");
    if (
      m.includes("model_weights_missing") ||
      m.includes("weights were not found")
    )
      return t("m131");
    if (m.includes("quota") || m.includes("limit") || m.includes("ratelimit"))
      return t("m091");
    if (m.includes("large") || m.includes("size") || m.includes("megapixel"))
      return t("m092");
    if (m.includes("timeout") || m.includes("timed out"))
      return t("m093");
    if (m.includes("permission") || m.includes("access"))
      return t("m094");
    return t("m089");
  }

  const formattedElapsed = computed(() => {
    const s = Math.floor(elapsedMs.value / 1000);
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${faNum(String(m).padStart(2, "0"))}:${faNum(String(r).padStart(2, "0"))}`;
  });

  const phaseLabel = computed(() => {
    const map = {
      idle: "m027",
      upload: "m132",
      ocr: "m121",
      combine: "m133",
      finalizing: "m051",
      done: "m134",
    };
    return t(map[overall.phase] || "m123");
  });

  const statusLabel = computed(() => {
    if (["pausing", "paused", "cancelling"].includes(overall.status)) {
      return t(`runtime.${overall.status}`);
    }
    if (decisionPending.value) return t("m135");
    if (overall.done) {
      if (overall.status === "stopped") return t("runtime.processingCancelled");
      return t(overall.status === "success" ? "m136" : "m137");
    }
    if (uploading.value) return t("m132");
    return phaseLabel.value;
  });

  const completedCount = computed(
    () => progressItems.value.filter((i) => i.progress).length,
  );

  const ocrBarPct = computed(() => {
    if (overall.total === 0) return 0;
    return Math.round((overall.ocrDone / overall.total) * 100);
  });

  const combineBarPct = computed(() => {
    if (overall.combineTotal === 0) return 0;
    return Math.round((overall.combineDone / overall.combineTotal) * 100);
  });
  const gpu = computed(() => overall.gpu || {});
  const gpuUtil = computed(() =>
    gpu.value.util !== null && gpu.value.util !== undefined
      ? gpu.value.util
      : null,
  );
  const gpuMemUsed = computed(() => gpu.value.mem_used || 0);
  const gpuMemTotal = computed(() => gpu.value.mem_total || 0);
  const gpuMemPct = computed(() =>
    gpuMemTotal.value > 0
      ? Math.min(100, Math.round((gpuMemUsed.value / gpuMemTotal.value) * 100))
      : 0,
  );
  const gpuTemp = computed(() => gpu.value.temp);

  const lastElapsedSec = computed(() => (overall.lastElapsedMs || 0) / 1000);
  const decodeTps = computed(() => {
    const s = lastElapsedSec.value;
    return s > 0 ? Math.round((overall.lastTokens || 0) / s) : 0;
  });

  const runningPdf = computed(
    () => overall.lastPages > 0 && overall.phase === "ocr",
  );
  const lastPageLabel = computed(() => {
    if (runningPdf.value)
      return t("runtime.pageOf", {
        page: faNum(overall.lastPage),
        total: faNum(overall.lastPages),
      });
    return "";
  });
  const etaSeconds = computed(() => {
    if (!overall.workerStats || overall.total === 0) return null;
    const st = overall.workerStats;
    const per = decodeTps.value;
    if (!per) return null;
    const remaining = Math.max(0, overall.total - overall.ocrDone);
    return Math.round((remaining * (overall.lastElapsedMs || 5000)) / 1000 / 1);
  });
  const etaLabel = computed(() => {
    const s = etaSeconds.value;
    if (s === null) return "—";
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${faNum(String(m).padStart(2, "0"))}:${faNum(String(r).padStart(2, "0"))}`;
  });

  const totalSize = computed(() =>
    selectedFiles.value.reduce((acc, f) => acc + f.size, 0),
  );

  const canUpload = computed(() =>
    selectedFiles.value.some((f) => f.status === "ok" && !f.dup),
  );

  const dupCount = computed(
    () => selectedFiles.value.filter((f) => f.dup).length,
  );

  const allFailures = computed(() => {
    const ocr = (overall.failed || []).map((f) => ({
      name: f.name,
      size: f.size,
      reason: friendlyError(f.error),
      stage: t("m121"),
    }));
    const merge = (overall.mergeFailed || []).map((n) => ({
      name: n,
      size: null,
      reason: t("m139"),
      stage: t("m048"),
    }));
    return ocr.concat(merge);
  });

  const failedCount = computed(() => allFailures.value.length);

  const hasReadyToMerge = computed(() =>
    (projectFiles.value || []).some((f) => f && f.processed && f.ocrDocId),
  );
  const mergeDisabled = computed(
    () =>
      uploading.value ||
      (isRunning.value && !decisionPending.value) ||
      !hasReadyToMerge.value,
  );

  function stepState(i) {
    const s = i + 1;
    if (s < currentStep.value || (s === currentStep.value && overall.done))
      return "done";
    if (s === currentStep.value) return "active";
    return "todo";
  }

  watch([projectFiles, isRunning, view], () => {
    if (view.value !== "project") return;
    if (isRunning.value || overall.done) {
      currentStep.value = 3;
    } else if (projectFiles.value.length) {
      currentStep.value = 2;
    } else {
      currentStep.value = 1;
    }
  });

  const { runGoogle, openStateSocket, showToast } = createOcrServices();

  // Domain actions receive the shared state and helpers, then expose only UI actions.
  const storeContext = {
    t, runGoogle, openStateSocket, showToast, ALLOWED_EXT, MAX_FILE_MB,
    MAX_CHUNK_BYTES, MAX_CHUNK_FILES,
    refreshing, loadingProjects, projects, projectDialogMode, projectDialogName,
    projectDialogTarget, projectDialogError, projectDialogOpen, projectDialogSaving,
    singlePageDialogOpen, singlePageTarget, singlePageNumber, singlePageSubmitting,
    currentProject, view, loadingFiles, projectFiles, registryHashes, lastResult,
    overall, isRunning, runControlBusy, uploading, uploadPct, runId, downloadUrl, progressItems,
    selectedFiles, currentStep, progressCard, dragActive, dupCount, faNum, genRunId,
    polling, decisionPending,
    pollDown, elapsedFinal, formattedElapsed, showDownloadModal, failedCount,
    hasReadyToMerge, retrying, retryMessage, startTime, elapsedMs,
  };
  const projectModule = createProjectActions(storeContext);
  Object.assign(storeContext, projectModule.actions);
  const { readProjectsCache } = projectModule;
  const projectActions = projectModule.actions;
  const uploadActions = createUploadActions(storeContext);
  Object.assign(storeContext, uploadActions);
  const processingModule = createProcessingActions(storeContext);
  Object.assign(storeContext, processingModule.lifecycle);
  const processingActions = processingModule.actions;

  const cachedList = readProjectsCache();
  if (Array.isArray(cachedList) && cachedList.length) {
    projects.value = cachedList;
    projectActions.loadProjects(true); // optimistic paint, then refresh in background
  } else {
    projectActions.loadProjects();
  }

  return {
    uiLocale,
    view,
    projects,
    currentProject,
    projectFiles,
    projectDialogOpen,
    projectDialogMode,
    projectDialogName,
    projectDialogSaving,
    projectDialogError,
    singlePageDialogOpen,
    singlePageTarget,
    singlePageNumber,
    singlePageSubmitting,
    loadingProjects,
    loadingFiles,
    refreshing,
    lastResult,
    projectQuery,
    projectPage,
    projectPageCount,
    visibleProjects,
    filteredProjects,
    fileQuery,
    filePage,
    filePageCount,
    visibleFiles,
    filteredFiles,
    isRunning,
    runControlBusy,
    progressItems,
    overall,
    downloadUrl,
    showDownloadModal,
    currentStep,
    steps,
    formattedElapsed,
    phaseLabel,
    statusLabel,
    completedCount,
    ocrBarPct,
    combineBarPct,
    stepState,
    faNum,
    mb,
    fileErrorText,
    friendlyError,
    gpu,
    gpuUtil,
    gpuMemUsed,
    gpuMemTotal,
    gpuMemPct,
    gpuTemp,
    decodeTps,
    lastPageLabel,
    runningPdf,
    etaSeconds,
    etaLabel,
    allFailures,
    hasReadyToMerge,
    mergeDisabled,
    failedCount,
    shortHash,
    inRegistry,
    canUpload,
    dupCount,
    totalSize,
    fileInput,
    progressCard,
    dragActive,
    selectedFiles,
    uploading,
    uploadPct,
    retrying,
    retryMessage,
    polling,
    pollDown,
    decisionPending,
    elapsedFinal,
    fmtDate,
    ...projectActions,
    ...uploadActions,
    ...processingActions,
  };
});
