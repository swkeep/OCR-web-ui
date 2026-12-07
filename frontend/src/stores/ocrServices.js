export function createOcrServices() {
  async function api(method, url, body) {
    const opts = { method: method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(url, opts);
    if (!res.ok) throw new Error("HTTP " + res.status);
    return res.status === 204 ? null : res.json();
  }

  // Maps the old google.script.run calls to the local REST API.
  function runGoogle(functionName, ...args) {
    switch (functionName) {
      case "getProjects":
        return api("GET", "/api/projects");
      case "createProject":
        return api("POST", "/api/projects", { name: args[0] });
      case "renameProject":
        return api("POST", "/api/projects/rename", {
          id: args[0],
          name: args[1],
        });
      case "deleteProject":
        return api("POST", "/api/projects/delete", { id: args[0] });
      case "getProject":
        return api("GET", "/api/project?id=" + encodeURIComponent(args[0]));
      case "removeProjectFile":
        return api("POST", "/api/files/remove", {
          projectId: args[0],
          fileId: args[1],
        });
      case "uploadToProject":
        return api("POST", "/api/upload", {
          projectId: args[0],
          files: args[1],
        });
      case "processProject":
        return api("POST", "/api/process", {
          projectId: args[0],
          runId: args[1],
        });
      case "processSingleFile":
        return api("POST", "/api/process-file", {
          projectId: args[0],
          fileId: args[1],
          runId: args[2],
        });
      case "ocrSinglePage":
        return api("POST", "/api/process-page", {
          projectId: args[0],
          fileId: args[1],
          pageNumber: args[2],
          runId: args[3],
        });
      case "pauseProcess":
        return api("POST", "/api/pause");
      case "resumeProcess":
        return api("POST", "/api/resume");
      case "stopProcess":
        return api("POST", "/api/stop");
      case "retryFailedFiles":
        return api("POST", "/api/retry");
      case "resolveFailures":
        return api("POST", "/api/resolve", { action: args[0] });
      case "mergeReadyFiles":
        return api("POST", "/api/merge", {
          projectId: args[0],
          runId: args[1],
        });
      default:
        return Promise.reject(new Error("unknown function: " + functionName));
    }
  }

  function openStateSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    return new WebSocket(`${protocol}//${window.location.host}/api/state/ws`);
  }
  function showToast(msg, kind = "info") {
    const container = document.getElementById("toast-container");
    const colors = {
      success: "bg-emerald-500/90 text-white border border-emerald-300/20",
      error: "bg-rose-500/90 text-white border border-rose-300/20",
      info: "bg-slate-700/90 text-white border border-slate-500/20",
      warn: "bg-amber-500/90 text-white border border-amber-300/20",
    };
    const icons = {
      success: "fa-circle-check",
      error: "fa-circle-exclamation",
      info: "fa-circle-info",
      warn: "fa-triangle-exclamation",
    };
    const toast = document.createElement("div");
    toast.className = `toast-enter w-full px-4 py-3 rounded-2xl shadow-2xl flex items-center gap-2.5 text-sm font-medium ${colors[kind] || colors.info}`;
    const icon = document.createElement("i");
    icon.className = `fas ${icons[kind] || icons.info}`;
    const label = document.createElement("span");
    label.className = "flex-1";
    label.textContent = msg;
    toast.append(icon, label);
    container.appendChild(toast);
    setTimeout(() => {
      toast.classList.remove("toast-enter");
      toast.classList.add("toast-leave");
      toast.addEventListener("animationend", () => toast.remove());
    }, 3400);
  }

  return { runGoogle, openStateSocket, showToast };
}
