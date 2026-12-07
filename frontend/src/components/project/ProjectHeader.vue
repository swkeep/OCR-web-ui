<template>
<div class="flex items-center justify-between gap-3 mb-6 flex-wrap">
      <div class="flex items-center gap-3 flex-wrap">
        <button
          @click="backToProjects"
          class="btn btn-ghost px-4 py-2.5 text-sm flex items-center gap-2"
        >
          <i
            :class="uiLocale === 'fa' ? 'fas fa-arrow-right' : 'fas fa-arrow-left'"
          ></i>
          {{ $t("ui.m008") }}
        </button>
        <h1 class="text-xl md:text-2xl font-black page-title">
          {{ currentProject.name }}
        </h1>
        <span class="chip hidden sm:inline-flex">
          <i class="fas fa-files"></i> {{ faNum(projectFiles.length) }}
          {{ $t("ui.m009") }}
        </span>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <button
          :disabled="mergeDisabled"
          @click="mergeNow"
          class="btn btn-ghost px-5 py-3 text-sm flex items-center gap-2 border-emerald-500/25 text-emerald-200 hover:text-emerald-100 disabled:opacity-40 disabled:cursor-not-allowed"
        >
          <i class="fas fa-file-circle-check"></i> {{ $t("ui.m044") }}
        </button>
        <button
          :disabled="isRunning || uploading || !projectFiles.length"
          @click="processProjectNow"
          class="btn btn-primary px-6 py-3 text-sm flex items-center gap-2 disabled:cursor-not-allowed"
        >
          <i :class="isRunning ? 'fas fa-spinner fa-spin' : 'fas fa-play'"></i>
          {{ $t(isRunning ? "ui.m045" : "ui.m046") }}
        </button>
      </div>
    </div>
</template>

<script>
import { useOcrView } from "../../composables/useOcrView";

export default {
  setup() {
    return useOcrView();
  },
};
</script>
