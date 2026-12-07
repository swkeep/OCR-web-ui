<template>
<section
          ref="progressCard"
          class="org-card org-card--b p-6 md:p-7 fade-up"
          style="animation-delay: 160ms"
        >
          <div class="flex items-center justify-between mb-6 gap-2 flex-wrap">
            <div>
              <h2 class="text-lg font-bold flex items-center gap-2">
                <span
                  class="w-3 h-3 rounded-full bg-[var(--accent)] inline-block"
                ></span>
                {{ $t("ui.m037") }}
              </h2>
              <p class="text-xs text-slate-500 mt-1">{{ $t("ui.m038") }}</p>
            </div>
            <div class="flex items-center gap-2 flex-wrap">
              <div
                v-if="isRunning || overall.phase !== 'idle'"
                :class="['chip', overall.done ? 'badge-success' : '']"
              >
                <i v-if="overall.done" class="fas fa-check-circle"></i>
                <i v-else-if="polling" class="fas fa-spinner fa-spin"></i>
                <i v-else="" class="fas fa-pause"></i>
                <span
                  v-if="polling &amp;&amp; !overall.done"
                  class="w-1.5 h-1.5 rounded-full bg-[var(--accent)] pulse-ring"
                ></span>
                {{ statusLabel }}
              </div>
              <div
                v-if="isRunning && !overall.done && overall.phase !== 'finalizing' && overall.status !== 'cancelling'"
                class="flex items-center gap-1.5"
              >
                <button
                  v-if="!decisionPending"
                  type="button"
                  @click="overall.status === 'paused' ? resumeProcess() : pauseProcess()"
                  :disabled="runControlBusy || overall.status === 'pausing'"
                  :aria-label="$t(overall.status === 'paused' ? 'ui.runtime.resume' : 'ui.runtime.pause')"
                  class="btn btn-ghost px-3 py-2 text-xs flex items-center gap-1.5 disabled:opacity-50"
                >
                  <i :class="overall.status === 'paused' ? 'fas fa-play' : 'fas fa-pause'"></i>
                  {{ $t(overall.status === 'paused' ? 'ui.runtime.resume' : overall.status === 'pausing' ? 'ui.runtime.pausing' : 'ui.runtime.pause') }}
                </button>
                <button
                  type="button"
                  @click="cancelProcess"
                  :disabled="runControlBusy"
                  :aria-label="$t('ui.runtime.cancelProcessing')"
                  class="btn btn-ghost px-3 py-2 text-xs flex items-center gap-1.5 text-rose-300 hover:text-rose-200 disabled:opacity-50"
                >
                  <i class="fas fa-xmark"></i>
                  {{ $t('ui.runtime.cancelProcessing') }}
                </button>
              </div>
            </div>
          </div>
          <div
            v-if="pollDown"
            class="mt-3 mb-4 rounded-2xl border border-amber-500/25 bg-amber-500/10 px-4 py-3 text-xs text-amber-200 flex items-center gap-2.5"
          >
            <i class="fas fa-wifi text-amber-300"></i>
            <span>{{ $t("ui.m039") }}</span>
          </div>
          <div
            v-if="lastResult &amp;&amp; lastResult.url &amp;&amp; !isRunning"
            class="mb-4 rounded-2xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 flex items-center gap-2.5"
          >
            <i class="fas fa-file-lines text-emerald-300"></i>
            <span class="flex-1 min-w-0">
              <span class="block text-xs text-emerald-100">{{
                $t("ui.m040")
              }}</span>
              <span class="block text-xs text-emerald-200/60 mt-0.5">
                <i class="fas fa-calendar-check"></i>
                {{ fmtDate(lastResult.at) }}
              </span>
            </span>
            <a
              :href="lastResult.url"
              target="_blank"
              class="text-xs text-emerald-200 hover:text-white font-bold flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-500/15 transition shrink-0"
            >
              <i class="fas fa-external-link-alt"></i> {{ $t("ui.m041") }}
            </a>
          </div>
          <ProgressGauge />
          <ProcessingDetails />
          
          <RuntimeMetrics />
        </section>
</template>

<script>
import { useOcrView } from "../../composables/useOcrView";
import ProgressGauge from "./ProgressGauge.vue";
import ProcessingDetails from "./ProcessingDetails.vue";
import RuntimeMetrics from "./RuntimeMetrics.vue";

export default {
  components: { ProgressGauge, ProcessingDetails, RuntimeMetrics },
  setup() {
    return useOcrView();
  },
};
</script>
