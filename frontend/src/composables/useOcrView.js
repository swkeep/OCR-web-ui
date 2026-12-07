import { storeToRefs } from "pinia";
import { useOcrStore } from "../stores/ocr";

const publicMethods = [
  "createProject", "closeProjectDialog", "saveProjectDialog", "deleteProject",
  "renameProject", "openProject", "refreshProject", "backToProjects",
  "removeProjectFile", "onInput", "onDrop", "removeSelected", "startUpload",
  "processProjectNow", "processSingleFile", "mergeNow", "retryFailed", "resolveDecision",
  "openSinglePageDialog", "closeSinglePageDialog", "ocrSinglePage",
  "pauseProcess", "resumeProcess", "cancelProcess",
  "closeDownloadModal", "openDownloadModal", "copyLink", "fmtDate", "faNum",
  "mb", "fileErrorText", "friendlyError", "shortHash", "inRegistry",
];

export function useOcrView() {
  const store = useOcrStore();
  const methods = Object.fromEntries(publicMethods.map((name) => [name, store[name]]));
  return { ...storeToRefs(store), ...methods };
}
