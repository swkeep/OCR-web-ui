<template>
<div class="mt-5 grid grid-cols-2 gap-2.5">
            <div class="stat-box p-3">
              <div
                class="text-xs text-slate-500 flex items-center gap-1.5"
              >
                <i class="fas fa-microchip text-[var(--accent)]"></i>
                {{ $t("ui.runtime.gpuLabel") }}
              </div>
              <div
                class="text-sm font-black text-slate-100 mt-0.5 truncate"
                :title="gpu.name || '—'"
              >
                {{
                  gpu.name
                    ? gpu.name.split(" (")[0]
                    : overall.workerLoading
                      ? $t("ui.m086")
                      : "—"
                }}
              </div>
              <div
                v-if="overall.workerLoading"
                class="text-xs text-amber-300 mt-0.5"
              >
                <i class="fas fa-spinner fa-spin"></i>
                <span v-if="overall.workerLoadPhase === 'gpu'"
                  >{{ $t("ui.runtime.workerTransferToGpu") }}</span
                >
                <span v-else-if="overall.workerLoadPhase === 'warmup'"
                  >{{ $t("ui.runtime.workerWarmup") }}</span
                >
                <span v-else="">{{ $t("ui.runtime.workerLoadingRam") }}</span>
                · {{ faNum(Math.round(overall.workerLoadSeconds || 0)) }}{{
                  $t("ui.runtime.secondsShort")
                }}
              </div>
              <div
                v-else-if="overall.workerLoaded"
                class="text-xs text-emerald-300 mt-0.5"
              >
                {{ $t("ui.m056") }}
              </div>
              <div
                v-else-if="overall.workerLoadPhase === 'error'"
                class="text-xs text-rose-300 mt-0.5"
                :title="friendlyError(overall.workerLoadError)"
              >
                {{ $t("ui.runtime.workerStartupFailed") }}
              </div>
              <div v-else="" class="text-xs text-slate-500 mt-0.5">
                {{ $t("ui.m057") }}
              </div>
              <div
                v-if="overall.workerLoading"
                class="mt-2 space-y-1 text-[0.65rem]"
              >
                <div
                  :class="[
                    'flex items-center gap-1.5',
                    ['gpu', 'warmup', 'ready'].includes(overall.workerLoadPhase)
                      ? 'text-emerald-300'
                      : overall.workerLoadPhase === 'ram'
                        ? 'text-amber-300'
                        : 'text-slate-500',
                  ]"
                >
                  <i
                    :class="[
                      'fas',
                      ['gpu', 'warmup', 'ready'].includes(
                        overall.workerLoadPhase,
                      )
                        ? 'fa-circle-check'
                        : overall.workerLoadPhase === 'ram'
                          ? 'fa-spinner fa-spin'
                          : 'fa-circle',
                    ]"
                  ></i>
                  {{ $t("ui.runtime.workerSystemRam") }}
                </div>
                <div
                  :class="[
                    'flex items-center gap-1.5',
                    ['warmup', 'ready'].includes(overall.workerLoadPhase)
                      ? 'text-emerald-300'
                      : overall.workerLoadPhase === 'gpu'
                        ? 'text-amber-300'
                        : 'text-slate-500',
                  ]"
                >
                  <i
                    :class="[
                      'fas',
                      ['warmup', 'ready'].includes(overall.workerLoadPhase)
                        ? 'fa-circle-check'
                        : overall.workerLoadPhase === 'gpu'
                          ? 'fa-spinner fa-spin'
                          : 'fa-circle',
                    ]"
                  ></i>
                  {{ $t("ui.runtime.workerGpuMemory") }}
                </div>
                <div
                  v-if="overall.workerLoadPhase === 'warmup'"
                  class="flex items-center gap-1.5 text-amber-300"
                >
                  <i class="fas fa-spinner fa-spin"></i>
                  {{ $t("ui.runtime.workerPreparingInference") }}
                </div>
              </div>
            </div>
            <div class="stat-box p-3">
              <div
                class="text-xs text-slate-500 flex items-center gap-1.5"
              >
                <i class="fas fa-bolt text-[var(--accent)]"></i>
                {{ $t("ui.m058") }}
              </div>
              <div
                class="text-xl font-black text-slate-100 tabular-nums mt-0.5"
              >
                {{
                  gpuUtil !== null
                    ? faNum(gpuUtil) + $t("ui.m166")
                    : "—"
                }}
              </div>
              <div
                class="mt-1.5 h-1.5 rounded-full bg-[var(--surface-2)] overflow-hidden"
              >
                <div
                  class="h-full rounded-full transition-all duration-500"
                  :class="gpuUtil !== null &amp;&amp; gpuUtil >= 70 ? 'bg-emerald-400/80' : 'bg-[var(--accent)]'"
                  :style="{ width: (gpuUtil !== null ? gpuUtil : 0) + '%' }"
                ></div>
              </div>
            </div>
            <div class="stat-box p-3">
              <div
                class="text-xs text-slate-500 flex items-center gap-1.5"
              >
                <i class="fas fa-memory text-[var(--accent)]"></i>
                {{ $t("ui.m059") }}
              </div>
              <div
                class="text-xl font-black text-slate-100 tabular-nums mt-0.5"
              >
                {{ faNum(gpuMemUsed)
                }}<span class="text-sm text-slate-500"
                  >/{{ faNum(gpuMemTotal) }}&nbsp;{{
                    $t("ui.runtime.gigabytes")
                  }}</span
                >
              </div>
              <div
                class="mt-1.5 h-1.5 rounded-full bg-[var(--surface-2)] overflow-hidden"
              >
                <div
                  class="h-full rounded-full transition-all duration-500"
                  :class="
                    gpuMemPct >= 85 ? 'bg-rose-400/80' : 'bg-[var(--accent)]'
                  "
                  :style="{ width: gpuMemPct + '%' }"
                ></div>
              </div>
            </div>
            <div class="stat-box p-3">
              <div
                class="text-xs text-slate-500 flex items-center gap-1.5"
              >
                <i class="fas fa-temperature-half text-orange-300"></i>
                {{ $t("ui.m060") }}
              </div>
              <div
                class="text-xl font-black text-slate-100 tabular-nums mt-0.5"
              >
                {{ gpuTemp !== null ? faNum(gpuTemp) + "°C" : "—" }}
              </div>
              <div class="text-xs text-slate-500 mt-1">
                {{ $t("ui.m125") }}
                {{
                  decodeTps > 0
                    ? faNum(decodeTps) + $t("ui.m126")
                    : "—"
                }}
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
