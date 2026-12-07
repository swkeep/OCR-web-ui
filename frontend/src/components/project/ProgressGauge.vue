<template>
<div class="flex flex-col items-center gap-6">
            <div class="relative w-36 h-36 shrink-0">
              <div
                class="relative w-full h-full rounded-full overflow-hidden border border-[var(--border)] bg-[var(--surface-2)]"
                role="progressbar"
                :aria-valuenow="overall.percent"
                aria-valuemin="0"
                aria-valuemax="100"
                :aria-label="$t('ui.progress.processing')"
              >
                <div
                  class="absolute inset-0 pointer-events-none"
                  style="
                    background: radial-gradient(
                      circle at 30% 25%,
                      rgba(255, 255, 255, 0.06),
                      transparent 55%
                    );
                  "
                ></div>
                <div
                  class="absolute inset-x-0 bottom-0 transition-all duration-1000 ease-out overflow-visible"
                  :style="{ height: overall.percent + '%' }"
                >
                  <svg
                    class="wave absolute left-0 -top-2.5 w-[200%] h-3"
                    viewBox="0 0 200 12"
                    preserveAspectRatio="none"
                  >
                    <path
                      fill="var(--accent)"
                      d="M0 6 C 16 0, 34 12, 50 6 S 84 0, 100 6 S 134 12, 150 6 S 184 0, 200 6 V 12 H 0 Z"
                    ></path>
                  </svg>
                  <div
                    class="w-full h-full"
                    style="background: var(--accent); opacity: 0.85"
                  ></div>
                  <span
                    class="bubble w-2 h-2"
                    style="left: 18%; animation-delay: 0s"
                  ></span>
                  <span
                    class="bubble w-1.5 h-1.5"
                    style="left: 42%; animation-delay: 1.1s"
                  ></span>
                  <span
                    class="bubble w-2.5 h-2.5"
                    style="left: 68%; animation-delay: 2.2s"
                  ></span>
                  <span
                    class="bubble w-1 h-1"
                    style="left: 84%; animation-delay: 0.6s"
                  ></span>
                </div>
                <div
                  class="absolute inset-0 flex flex-col items-center justify-center pointer-events-none"
                >
                  <span
                    class="text-4xl font-black text-white drop-shadow tabular-nums"
                    >{{ overall.percent }}{{ $t("ui.m166") }}</span
                  >
                  <span class="text-[0.65rem] text-slate-400 mt-1">{{
                    phaseLabel
                  }}</span>
                </div>
              </div>
            </div>
            <div class="w-full grid grid-cols-2 gap-2.5">
              <div class="stat-box p-3">
                <div
                  class="text-xs text-slate-500 flex items-center gap-1.5"
                >
                  <i class="fas fa-images text-[var(--accent)]"></i>
                  {{ $t("ui.m042") }}
                </div>
                <div
                  class="text-xl font-black text-slate-100 tabular-nums mt-0.5"
                >
                  {{ faNum(overall.total) }}
                </div>
              </div>
              <div class="stat-box p-3">
                <div
                  class="text-xs text-slate-500 flex items-center gap-1.5"
                >
                  <i class="fas fa-magnifying-glass text-[var(--accent)]"></i>
                  {{ $t("ui.m047") }}
                </div>
                <div
                  class="text-xl font-black text-slate-100 tabular-nums mt-0.5"
                >
                  {{ faNum(overall.ocrDone)
                  }}<span class="text-sm text-slate-500"
                    >/{{ faNum(overall.total) }}</span
                  >
                </div>
              </div>
              <div class="stat-box p-3">
                <div
                  class="text-xs text-slate-500 flex items-center gap-1.5"
                >
                  <i class="fas fa-layer-group text-[var(--accent)]"></i>
                  {{ $t("ui.m048") }}
                </div>
                <div
                  class="text-xl font-black text-slate-100 tabular-nums mt-0.5"
                >
                  {{ faNum(overall.combineDone)
                  }}<span class="text-sm text-slate-500"
                    >/{{ faNum(overall.combineTotal) }}</span
                  >
                </div>
              </div>
              <div class="stat-box p-3">
                <div
                  class="text-xs text-slate-500 flex items-center gap-1.5"
                >
                  <i class="fas fa-clock text-emerald-400"></i>
                  {{ $t("ui.m049") }}
                </div>
                <div
                  class="text-xl font-black text-slate-100 tabular-nums mt-0.5"
                >
                  {{ formattedElapsed }}
                </div>
                <div
                  v-if="isRunning &amp;&amp; etaSeconds !== null"
                  class="text-xs text-slate-400 mt-1"
                >
                  <i class="fas fa-hourglass-half"></i> {{ $t("ui.m050") }}
                  {{ etaLabel }}
                </div>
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
