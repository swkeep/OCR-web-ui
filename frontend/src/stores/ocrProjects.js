export function createProjectActions(ctx) {
  const {
    t, runGoogle, showToast, refreshing, loadingProjects, projects,
    projectDialogMode, projectDialogName, projectDialogTarget, projectDialogError,
    projectDialogOpen, projectDialogSaving, currentProject, view, loadingFiles,
    projectFiles, registryHashes, lastResult, overall, isRunning, uploading,
    decisionPending,
    singlePageDialogOpen, singlePageTarget, singlePageSubmitting,
    uploadPct, runId, downloadUrl, progressItems, selectedFiles, currentStep,
  } = ctx;
  const PROJECTS_CACHE_KEY = "ocr_projects_cache_v1";

  function readProjectsCache() {
    try {
      const raw = localStorage.getItem(PROJECTS_CACHE_KEY);
      if (!raw) return null;
      const list = JSON.parse(raw);
      return Array.isArray(list) ? list : null;
    } catch (e) {
      return null;
    }
  }

  function writeProjectsCache(list) {
    try {
      localStorage.setItem(PROJECTS_CACHE_KEY, JSON.stringify(list));
    } catch (e) {}
  }

  async function loadProjects(silent) {
    if (silent) {
      refreshing.value = true;
    } else {
      loadingProjects.value = true;
    }
    try {
      const res = await runGoogle("getProjects");
      const list = Array.isArray(res) ? res : [];
      projects.value = list;
      writeProjectsCache(list);
    } catch (e) {
      console.error("getProjects error", e);
      showToast(t("m095"), "error");
    } finally {
      if (silent) refreshing.value = false;
      else loadingProjects.value = false;
    }
  }

  function createProject() {
    projectDialogMode.value = "create";
    projectDialogName.value = "";
    projectDialogTarget.value = null;
    projectDialogError.value = "";
    projectDialogOpen.value = true;
  }

  function renameProject(p) {
    projectDialogMode.value = "rename";
    projectDialogName.value = p.name;
    projectDialogTarget.value = p;
    projectDialogError.value = "";
    projectDialogOpen.value = true;
  }

  function closeProjectDialog() {
    if (projectDialogSaving.value) return;
    projectDialogOpen.value = false;
    projectDialogTarget.value = null;
    projectDialogError.value = "";
  }

  async function saveProjectDialog() {
    const name = projectDialogName.value.trim().slice(0, 60);
    if (!name) {
      projectDialogError.value = "required";
      return;
    }
    if (
      projectDialogMode.value === "rename" &&
      name === projectDialogTarget.value?.name
    ) {
      closeProjectDialog();
      return;
    }

    projectDialogSaving.value = true;
    projectDialogError.value = "";
    try {
      const isRename = projectDialogMode.value === "rename";
      const res = isRename
        ? await runGoogle("renameProject", projectDialogTarget.value.id, name)
        : await runGoogle("createProject", name);
      if (res && res.status === "success") {
        projectDialogOpen.value = false;
        projectDialogTarget.value = null;
        projectDialogError.value = "";
        showToast(t(isRename ? "m100" : "m097"), "success");
        await loadProjects(true);
      } else if (res && res.reason === "project-exists") {
        projectDialogError.value = "duplicate";
      } else {
        projectDialogError.value = "failed";
      }
    } catch (e) {
      console.error("save project error", e);
      projectDialogError.value = "failed";
    } finally {
      projectDialogSaving.value = false;
    }
  }

  async function deleteProject(p) {
    if (!confirm(t("runtime.confirmDeleteProject", { name: p.name })))
      return;
    try {
      await runGoogle("deleteProject", p.id);
      await loadProjects();
      showToast(t("m101"), "info");
    } catch (e) {
      console.error("deleteProject error", e);
      showToast(t("m142"), "error");
    }
  }

  async function openProject(p) {
    currentProject.value = { id: p.id, name: p.name };
    view.value = "project";
    resetRunState();
    await loadProjectFiles();
  }

  async function loadProjectFiles() {
    if (!currentProject.value) return;
    loadingFiles.value = true;
    try {
      const res = await runGoogle("getProject", currentProject.value.id);
      if (!res) {
        showToast(t("m102"), "error");
        backToProjects();
        return;
      }
      currentProject.value.name = res.name;
      projectFiles.value = Array.isArray(res.files) ? res.files : [];
      registryHashes.value = Array.isArray(res.registryHashes)
        ? res.registryHashes
        : [];
      lastResult.value = res.lastResult || null;
      // Re-seed the progress card from persisted state so the
      // stats + merge link survive page reloads.
      const processedCount = projectFiles.value.filter(
        (f) => f && f.processed,
      ).length;
      Object.assign(overall, {
        total: projectFiles.value.length,
        ocrDone: processedCount,
        combineTotal: lastResult.value ? processedCount : 0,
        combineDone: lastResult.value ? processedCount : 0,
        percent: lastResult.value
          ? 100
          : projectFiles.value.length
            ? Math.min(
                60,
                Math.round((processedCount / projectFiles.value.length) * 60),
              )
            : 0,
        phase: "idle",
        status: "idle",
        done: false,
        singlePage: false,
        singlePageNumber: 0,
        singlePageTotal: 0,
        singleFile: false,
      });
    } catch (e) {
      console.error("getProject error", e);
      showToast(t("m143"), "error");
    } finally {
      loadingFiles.value = false;
    }
  }

  async function refreshProject() {
    await loadProjectFiles();
    showToast(t("m103"), "info");
  }

  function backToProjects() {
    try {
      runGoogle("stopProcess").catch(() => {});
    } catch (e) {}
    ctx.stopPolling();
    ctx.stopTimer();
    resetRunState();
    view.value = "projects";
    currentProject.value = null;
    projectFiles.value = [];
    selectedFiles.value = [];
    loadProjects(true);
  }

  function resetRunState() {
    isRunning.value = false;
    uploading.value = false;
    decisionPending.value = false;
    uploadPct.value = 0;
    runId.value = null;
    singlePageDialogOpen.value = false;
    singlePageTarget.value = null;
    singlePageSubmitting.value = false;
    downloadUrl.value = null;
    progressItems.value = [];
    selectedFiles.value = [];
    Object.assign(overall, {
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
    currentStep.value = 1;
  }

  async function removeProjectFile(f) {
    if (isRunning.value) return;
    if (!confirm(t("runtime.confirmDeleteFile", { name: f.name }))) return;
    try {
      await runGoogle("removeProjectFile", currentProject.value.id, f.id);
      await loadProjectFiles();
      showToast(t("m104"), "info");
    } catch (e) {
      console.error("removeProjectFile error", e);
      showToast(t("m144"), "error");
    }
  }

  return {
    readProjectsCache,
    actions: {
      loadProjects, createProject, renameProject, closeProjectDialog,
      saveProjectDialog, deleteProject, openProject, loadProjectFiles,
      refreshProject, backToProjects, removeProjectFile,
    },
  };
}
