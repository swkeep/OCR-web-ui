<template>
          <div class="mt-6 space-y-3">
            <div>
              <div class="flex items-center justify-between text-xs mb-1.5">
                <span
                  class="text-slate-300 font-medium flex items-center gap-1.5"
                >
                  <i
                    class="fas fa-magnifying-glass text-[var(--accent)] text-[0.65rem]"
                  ></i>
                  {{ $t("ui.m121") }}
                </span>
                <span class="text-slate-500 tabular-nums"
                  >{{ faNum(overall.ocrDone) }} /
                  {{ faNum(overall.total) }}</span
                >
              </div>
              <div
                class="h-2 rounded-full bg-[var(--surface-2)] overflow-hidden"
              >
                <div
                  class="h-full rounded-full bg-[var(--accent)] transition-all duration-500"
                  :style="{ width: ocrBarPct + '%' }"
                ></div>
              </div>
            </div>
            <div>
              <div class="flex items-center justify-between text-xs mb-1.5">
                <span
                  class="text-slate-300 font-medium flex items-center gap-1.5"
                >
                  <i
                    class="fas fa-layer-group text-[var(--accent)] text-[0.65rem]"
                  ></i>
                  {{ $t("ui.m122") }}
                </span>
                <span class="text-slate-500 tabular-nums"
                  >{{ faNum(overall.combineDone) }} /
                  {{ faNum(overall.combineTotal) }}</span
                >
              </div>
              <div
                class="h-2 rounded-full bg-[var(--surface-2)] overflow-hidden"
              >
                <div
                  class="h-full rounded-full bg-[var(--accent)] transition-all duration-500"
                  :style="{ width: combineBarPct + '%' }"
                ></div>
              </div>
            </div>
          </div>
          <div
            v-if="overall.phase === 'ocr' &amp;&amp; overall.lastFile"
            class="mt-5 rounded-2xl bg-black/25 border border-[var(--border)] px-4 py-3"
          >
            <div class="flex items-center gap-3">
              <span
                class="w-9 h-9 rounded-full bg-[var(--accent)]/15 flex items-center justify-center text-[var(--accent)] text-sm shrink-0"
              >
                <i class="fas fa-file-arrow-up"></i>
              </span>
              <div class="flex-1 min-w-0">
                <div class="text-xs text-slate-500">{{ $t("ui.m123") }}</div>
                <div class="text-sm font-bold truncate text-slate-100">
                  {{ overall.lastFile }}
                </div>
                <div
                  v-if="lastElapsedSec > 0"
                  class="text-xs text-amber-300 mt-0.5 flex items-center gap-1.5 tabular-nums"
                >
                  <i class="fas fa-spinner fa-spin"></i>
                  <span
                    >{{ faNum(Math.round(lastElapsedSec)) }}
                    {{ $t("ui.m124") }}</span
                  >
                </div>
                <div
                  v-if="runningPdf"
                  class="text-xs text-slate-400 mt-0.5 flex items-center gap-2"
                >
                  <i class="fas fa-file-pdf text-rose-300"></i>
                  <span>{{ lastPageLabel }}</span>
                  <span v-if="decodeTps > 0" class="text-emerald-300">
                    <i class="fas fa-gauge-high"></i> {{ faNum(decodeTps) }}
                    {{ $t("ui.m052") }}
                  </span>
                </div>
              </div>
              <div
                v-if="overall.lastTokens"
                class="text-xs text-slate-400 tabular-nums shrink-0"
              >
                <span class="block"
                  >{{ faNum(overall.lastTokens) }} {{ $t("ui.m053") }}</span
                >
                <span v-if="decodeTps > 0" class="block text-emerald-300"
                  >{{ faNum(decodeTps) }}/s</span
                >
              </div>
            </div>
            <div v-if="runningPdf" class="mt-2.5">
              <div
                class="flex items-center justify-between text-[0.65rem] text-slate-500 mb-1"
              >
                <span>{{ $t("ui.m054") }}</span>
                <span class="tabular-nums"
                  >{{
                    faNum(
                      Math.round((overall.lastPage / overall.lastPages) * 100),
                    )
                  }}{{ $t("ui.m166") }}</span
                >
              </div>
              <div
                class="h-1.5 rounded-full bg-[var(--surface-2)] overflow-hidden"
              >
                <div
                  class="h-full rounded-full bg-emerald-400/80 transition-all duration-500"
                  :style="{
                    width:
                      (overall.lastPages
                        ? (overall.lastPage / overall.lastPages) * 100
                        : 0) + '%',
                  }"
                ></div>
              </div>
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
