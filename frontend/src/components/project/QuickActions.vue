<template>
<section class="org-card p-5 fade-up" style="animation-delay: 240ms">
          <h3 class="text-sm font-bold mb-3 flex items-center gap-2">
            <span
              class="w-2.5 h-2.5 rounded-full bg-[var(--warning)] inline-block"
            ></span>
            {{ $t("ui.m072") }}
          </h3>
          <div class="space-y-2">
            <button
              v-if="downloadUrl"
              @click="openDownloadModal"
              class="btn btn-success w-full text-right rounded-2xl px-4 py-2.5 text-sm flex items-center justify-between group"
            >
              <span class="flex items-center gap-2"
                ><i class="fas fa-download"></i> {{ $t("ui.m080") }}</span
              >
              <i
                class="fas fa-chevron-left text-emerald-800 text-xs group-hover:-translate-x-0.5 transition-transform"
              ></i>
            </button>
            <button
              @click="refreshProject"
              :disabled="isRunning || uploading"
              class="btn btn-ghost w-full text-right rounded-2xl px-4 py-2.5 text-sm flex items-center justify-between group disabled:opacity-50"
            >
              <span class="flex items-center gap-2"
                ><i class="fas fa-rotate-left text-slate-400"></i>
                {{ $t("ui.m075") }}</span
              >
              <i
                class="fas fa-chevron-left text-slate-500 text-xs group-hover:-translate-x-0.5 transition-transform"
              ></i>
            </button>
          </div>
        </section>
</template>

<script>
import { useOcrView } from "../../composables/useOcrView";

export default {
  setup() {
    return useOcrView();
  },
};
</script>
