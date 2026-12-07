<template>
<transition name="modal-fade">
    <div
      v-if="showDownloadModal"
      class="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div
        @click.self="closeDownloadModal"
        class="absolute inset-0 modal-backdrop"
      ></div>
      <div
        class="relative org-card org-card--b w-full max-w-sm rounded-[2.2rem] p-7 text-center modal-enter"
      >
        <div class="success-pop text-emerald-400 text-6xl mb-3">
          <i class="fas fa-circle-check"></i>
        </div>
        <h2 class="text-xl font-bold mb-1">
          {{
            $t(
              overall.singlePage
                ? "ui.runtime.singlePageTitle"
                : overall.singleFile
                  ? "ui.runtime.singleFileTitle"
                  : "ui.m076",
            )
          }}
        </h2>
        <p v-if="overall.singlePage" class="text-slate-400 text-sm mb-1">
          {{
            $t("ui.runtime.singlePageReady", {
              page: faNum(overall.singlePageNumber),
              total: faNum(overall.singlePageTotal),
            })
          }}
        </p>
        <p v-else-if="overall.singleFile" class="text-slate-400 text-sm mb-1">
          {{ $t("ui.runtime.singleFileReady") }}
        </p>
        <p v-else class="text-slate-400 text-sm mb-1">{{ $t("ui.m077") }}</p>
        <p v-if="failedCount > 0" class="text-xs text-rose-300/90 mb-1">
          ⚠ {{ faNum(failedCount) }} {{ $t("ui.m078") }}
        </p>
        <p v-if="elapsedFinal" class="text-xs text-slate-500 mb-5">
          <i class="fas fa-stopwatch ml-1"></i> {{ $t("ui.m079") }}
          {{ elapsedFinal }}
        </p>
        <div class="space-y-2.5">
          <a
            :href="downloadUrl"
            target="_blank"
            class="btn btn-success w-full rounded-full py-3 text-sm flex items-center justify-center gap-2"
          >
            <i class="fas fa-download"></i> {{ $t("ui.m080") }}
          </a>
          <button
            @click="copyLink"
            class="btn btn-ghost w-full rounded-full py-2.5 text-sm flex items-center justify-center gap-2"
          >
            <i class="fas fa-copy"></i> {{ $t("ui.m081") }}
          </button>
          <button
            @click="closeDownloadModal"
            class="w-full py-2 text-sm text-slate-400 hover:text-white transition"
          >
            {{ $t("ui.m082") }}
          </button>
        </div>
      </div>
    </div>
  </transition>
</template>

<script>
import { useOcrView } from "../../composables/useOcrView";
export default { setup() { return useOcrView(); } };
</script>
