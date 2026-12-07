<template>
<section
          class="org-card p-6 md:p-7 fade-up"
          style="animation-delay: 80ms"
        >
          <div class="flex items-center justify-between mb-4">
            <h2 class="text-lg font-bold flex items-center gap-2">
              <span
                class="w-3 h-3 rounded-full bg-[var(--success)] inline-block"
              ></span>
              {{ $t("ui.m030") }}
            </h2>
            <div class="flex items-center gap-2">
              <span class="chip"
                >{{ faNum(projectFiles.length) }} {{ $t("ui.m009") }}</span
              >
              <button
                @click="refreshProject"
                :disabled="isRunning || uploading"
                :aria-label="$t('ui.actions.refreshProject')"
                :title="$t('ui.actions.refreshProject')"
                class="text-xs text-slate-500 hover:text-white transition disabled:opacity-40"
              >
                <i class="fas fa-rotate-left"></i>
              </button>
            </div>
          </div>
          <div v-if="loadingFiles" class="space-y-1.5">
            <div
              v-for="n in 4"
              :key="'lf' + n"
              class="shimmer rounded-2xl px-3 py-3.5"
            ></div>
          </div>
          <template v-else-if="projectFiles.length">
            <div class="relative mb-3">
              <i
                class="fas fa-magnifying-glass absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm"
              ></i>
              <input
                v-model="fileQuery"
                type="text"
                class="w-full rounded-xl bg-[var(--surface-2)] border border-[var(--border)] px-4 py-2 pr-10 text-sm text-slate-200 placeholder:text-slate-600 focus:border-[var(--accent)] focus:outline-none transition"
                :placeholder="$t('ui.m031')"
              />
            </div>
            <div
              v-if="filteredFiles.length"
              class="space-y-1.5 max-h-72 overflow-y-auto scroll-slim pr-1"
            >
              <div
                v-for="f in visibleFiles"
                :key="f.id"
                class="file-row px-3 py-2.5 flex items-center gap-3"
              >
                <span
                  class="w-9 h-9 rounded-full flex items-center justify-center text-sm shrink-0"
                  :class="
                    f.processed
                      ? 'bg-emerald-500/10 text-emerald-400'
                      : 'bg-slate-500/10 text-slate-400'
                  "
                >
                  <i :class="f.processed ? 'fas fa-check' : 'fas fa-clock'"></i>
                </span>
                <div class="flex-1 min-w-0">
                  <div class="text-sm font-medium truncate">{{ f.name }}</div>
                  <div
                    class="text-xs text-slate-500 mt-0.5 flex items-center gap-2 flex-wrap"
                  >
                    <span>{{ faNum(mb(f.size)) }} {{ $t("ui.m115") }}</span>
                    <span
                      v-if="f.hash"
                      class="font-mono text-slate-600"
                      :title="f.hash"
                      >{{ shortHash(f.hash) }}</span
                    >
                  </div>
                </div>
                <span
                  :class="[
                    'chip shrink-0',
                    f.processed
                      ? 'badge-success'
                      : inRegistry(f.hash)
                        ? 'badge-processing'
                        : '',
                  ]"
                >
                  <i
                    :class="
                      f.processed
                        ? 'fas fa-circle-check'
                        : inRegistry(f.hash)
                          ? 'fas fa-rotate'
                          : 'fas fa-clock'
                    "
                  ></i>
                  {{
                    $t(
                      f.processed
                        ? "ui.m032"
                        : inRegistry(f.hash)
                          ? "ui.m033"
                          : "ui.m034",
                    )
                  }}
                </span>
                <button
                  type="button"
                  @click="processSingleFile(f)"
                  :disabled="isRunning || uploading"
                  :aria-label="$t('ui.actions.processFile', { name: f.name })"
                  :title="$t('ui.actions.processFile', { name: f.name })"
                  class="h-8 px-2 rounded-lg flex items-center justify-center gap-1.5 text-xs font-medium text-slate-500 hover:text-[var(--accent)] hover:bg-[var(--accent-soft)] transition disabled:opacity-40 shrink-0"
                >
                  <i class="fas fa-play text-[10px]"></i>
                  <span>{{ $t("ui.actions.processFileShort") }}</span>
                </button>
                <button
                  v-if="f.name.toLowerCase().endsWith('.pdf')"
                  type="button"
                  @click="openSinglePageDialog(f)"
                  :disabled="isRunning || uploading"
                  :aria-label="$t('ui.actions.ocrPage', { name: f.name })"
                  :title="$t('ui.actions.ocrPage', { name: f.name })"
                  class="w-8 h-8 rounded-full flex items-center justify-center text-slate-500 hover:text-[var(--accent)] hover:bg-[var(--accent-soft)] transition disabled:opacity-40 shrink-0"
                >
                  <i class="fas fa-file-circle-plus text-sm"></i>
                </button>
                <button
                  @click="removeProjectFile(f)"
                  :aria-label="$t('ui.actions.removeFile', { name: f.name })"
                  :title="$t('ui.actions.removeFile', { name: f.name })"
                  class="text-slate-500 hover:text-rose-400 transition text-sm shrink-0"
                >
                  <i class="fas fa-trash-can"></i>
                </button>
              </div>
            </div>
            <div v-else="" class="py-10 text-center text-slate-500">
              <i
                class="fas fa-magnifying-glass text-3xl mb-2 text-slate-600"
              ></i>
              <p class="text-sm">{{ $t("ui.m035") }}</p>
            </div>
            <div
              v-if="filePageCount > 1"
              class="flex items-center justify-center gap-1.5 mt-3"
            >
              <button
                @click="filePage = Math.max(1, filePage - 1)"
                :disabled="filePage <= 1"
                class="pager-btn"
              >
                <i
                  :class="uiLocale === 'fa' ? 'fas fa-chevron-right text-xs' : 'fas fa-chevron-left text-xs'"
                ></i>
              </button>
              <button
                v-for="n in filePageCount"
                :key="'fg' + n"
                @click="filePage = n"
                :class="['pager-btn', n === filePage ? 'pager-btn-active' : '']"
              >
                {{ faNum(n) }}
              </button>
              <button
                @click="filePage = Math.min(filePageCount, filePage + 1)"
                :disabled="filePage >= filePageCount"
                class="pager-btn"
              >
                <i
                  :class="uiLocale === 'fa' ? 'fas fa-chevron-left text-xs' : 'fas fa-chevron-right text-xs'"
                ></i>
              </button>
            </div>
          </template>
          <div v-else="" class="py-14 text-center text-slate-500">
            <i class="fas fa-folder-open text-4xl mb-3 text-slate-600"></i>
            <p class="text-sm">{{ $t("ui.m036") }}</p>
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
