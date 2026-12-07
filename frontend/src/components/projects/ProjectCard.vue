<template>
<div
          @click="openProject(project)"
          class="org-card p-5 cursor-pointer transition hover:-translate-y-0.5"
          :dir="uiLocale === 'fa' ? 'rtl' : 'ltr'"
        >
          <div class="flex items-start justify-between mb-3">
            <span
              class="w-11 h-11 rounded-2xl bg-[var(--accent-soft)] flex items-center justify-center text-[var(--accent)]"
            >
              <i class="fas fa-folder"></i>
            </span>
            <div class="flex items-center gap-1">
              <button
                @click.stop="renameProject(project)"
                :aria-label="$t('ui.actions.renameProject', { name: project.name })"
                class="w-8 h-8 rounded-full flex items-center justify-center text-slate-500 hover:text-sky-400 hover:bg-sky-500/10 transition"
                :title="$t('ui.actions.renameProject', { name: project.name })"
              >
                <i class="fas fa-pen text-xs"></i>
              </button>
              <button
                @click.stop="deleteProject(project)"
                :aria-label="$t('ui.actions.deleteProject', { name: project.name })"
                class="w-8 h-8 rounded-full flex items-center justify-center text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition"
              >
                <i class="fas fa-trash-can text-sm"></i>
              </button>
            </div>
          </div>
          <div class="text-base font-bold truncate">{{ project.name }}</div>
          <div class="flex items-center gap-2 mt-2 text-xs flex-wrap">
            <span class="chip"
              ><i class="fas fa-files"></i> {{ faNum(project.fileCount) }}
              {{ $t("ui.m009") }}</span
            >
            <span class="chip"
              ><i class="fas fa-circle-check"></i> {{ faNum(project.processedCount) }}
              {{ $t("ui.m011") }}</span
            >
          </div>
          <div
            class="flex items-center gap-3 mt-2.5 text-xs text-slate-500 flex-wrap"
          >
            <span class="flex items-center gap-1"
              ><i class="fas fa-calendar-plus"></i> {{ $t("ui.m012") }}
              {{ fmtDate(project.createdAt) }}</span
            >
            <span class="flex items-center gap-1"
              ><i class="fas fa-clock-rotate-left"></i> {{ $t("ui.m013") }}
              {{ fmtDate(project.updatedAt) }}</span
            >
          </div>
        </div>
</template>

<script>
import { useOcrView } from "../../composables/useOcrView";

export default {
  props: {
    project: { type: Object, required: true },
  },
  setup() {
    return useOcrView();
  },
};
</script>
