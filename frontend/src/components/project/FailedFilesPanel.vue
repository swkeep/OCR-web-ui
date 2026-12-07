<template>
<section
          v-if="failedCount > 0"
          class="org-card org-card--warn p-6 fade-up"
          style="animation-delay: 200ms"
        >
          <div class="flex items-center gap-3 mb-4">
            <span
              class="w-10 h-10 rounded-full bg-rose-500/15 border border-rose-400/25 flex items-center justify-center text-rose-300"
            >
              <i class="fas fa-triangle-exclamation"></i>
            </span>
            <div>
              <h3 class="font-bold text-rose-100">
                {{ faNum(failedCount) }} {{ $t("ui.m061") }}
              </h3>
              <p class="text-xs text-rose-200/70">
                {{ $t("ui.m062") }} {{ $t("ui.m129") }}
              </p>
            </div>
          </div>
          <div class="space-y-2 max-h-56 overflow-y-auto scroll-slim">
            <div
              v-for="(f, idx) in allFailures"
              :key="idx"
              class="rounded-2xl bg-black/25 border border-rose-500/10 px-4 py-3 flex items-center gap-3"
            >
              <span
                class="w-8 h-8 rounded-full bg-rose-500/15 flex items-center justify-center text-rose-300 text-xs shrink-0"
              >
                <i class="fas fa-file-circle-xmark"></i>
              </span>
              <div class="flex-1 min-w-0">
                <div class="text-sm font-medium truncate text-rose-50">
                  {{ f.name }}
                </div>
                <div class="text-xs text-rose-200/60 mt-0.5">
                  {{ f.reason }}
                </div>
              </div>
              <div class="text-xs text-rose-200/50 tabular-nums shrink-0">
                <span v-if="f.size !== null"
                  >{{ faNum(mb(f.size)) }} {{ $t("ui.m115") }}</span
                >
                <span v-else="">—</span>
              </div>
            </div>
          </div>
          <div v-if="decisionPending" class="mt-4 space-y-2">
            <template v-if="overall.failed &amp;&amp; overall.failed.length">
              <button
                @click="resolveDecision('retry')"
                class="btn btn-primary w-full px-5 py-3 text-sm flex items-center justify-center gap-2"
              >
                <i class="fas fa-rotate-right"></i> {{ $t("ui.m064") }}
              </button>
              <button
                @click="resolveDecision('merge_now')"
                class="btn btn-ghost w-full px-5 py-3 text-sm flex items-center justify-center gap-2 border-emerald-500/25 text-emerald-200 hover:text-emerald-100"
              >
                <i class="fas fa-file-circle-check"></i> {{ $t("ui.m065") }}
              </button>
              <p class="text-xs text-slate-400 mt-1 text-center">
                {{ $t("ui.m066") }} {{ $t("ui.m067") }}
              </p>
            </template>
            <template v-else="">
              <p
                class="text-xs text-emerald-200/80 mt-1 text-center flex items-center justify-center gap-1.5"
              >
                <i class="fas fa-circle-check"></i> {{ $t("ui.m068") }}
              </p>
              <button
                @click="resolveDecision('merge_now')"
                class="btn btn-primary w-full px-5 py-3 text-sm flex items-center justify-center gap-2"
              >
                <i class="fas fa-file-circle-check"></i> {{ $t("ui.m069") }}
              </button>
            </template>
          </div>
          <button
            v-else-if="overall.done &amp;&amp; !isRunning"
            @click="retryFailed"
            :disabled="retrying"
            class="btn btn-ghost w-full mt-4 px-5 py-3 text-sm flex items-center justify-center gap-2 border-rose-500/25 text-rose-200 hover:text-rose-100 disabled:opacity-50"
          >
            <i
              :class="
                retrying ? 'fas fa-spinner fa-spin' : 'fas fa-rotate-right'
              "
            ></i>
            {{
              $t(retrying ? "ui.m070" : "ui.m064")
            }}
          </button>
          <p
            v-if="retryMessage"
            class="text-xs text-rose-200/70 mt-3 text-center"
          >
            {{
              retryMessage
                ? $t(`ui.${retryMessage.key}`, retryMessage.params)
                : ""
            }}
          </p>
          <div
            v-if="overall.failedDocs &amp;&amp; overall.failedDocs.length"
            class="mt-4"
          >
            <p class="text-xs text-rose-200/70 mb-2 flex items-center gap-2">
              <i class="fas fa-file-lines"></i> {{ $t("ui.m071") }}
            </p>
            <div class="space-y-1.5">
              <a
                v-for="d in overall.failedDocs"
                :key="d.url"
                :href="d.url"
                target="_blank"
                class="flex items-center gap-2 text-xs text-rose-100/90 hover:text-white px-3 py-2 rounded-xl bg-black/25 border border-rose-500/10 transition truncate"
              >
                <i
                  class="fas fa-external-link-alt text-rose-300 text-[0.65rem]"
                ></i>
                <span class="truncate">{{ d.name }}</span>
              </a>
            </div>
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
