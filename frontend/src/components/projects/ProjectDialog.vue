<template>
<transition name="modal-fade">
    <div
      v-if="projectDialogOpen"
      class="fixed inset-0 z-[120] flex items-center justify-center p-4"
      @keydown.esc.stop.prevent="closeProjectDialog"
    >
      <div
        class="absolute inset-0 modal-backdrop"
        @click.self="closeProjectDialog"
      ></div>
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="project-dialog-title"
        class="relative org-card org-card--b w-full max-w-md p-6 sm:p-7 modal-enter"
      >
        <div class="flex items-start gap-4 mb-6">
          <span
            class="w-11 h-11 shrink-0 rounded-2xl bg-[var(--accent-soft)] text-[var(--accent)] flex items-center justify-center"
          >
            <i class="fas fa-folder-plus"></i>
          </span>
          <div class="flex-1 min-w-0">
            <h2 id="project-dialog-title" class="text-xl font-bold">
              {{
                projectDialogMode === "rename"
                  ? $t("ui.projectDialog.renameTitle")
                  : $t("ui.projectDialog.createTitle")
              }}
            </h2>
            <p class="text-sm text-slate-400 mt-1">
              {{ $t("ui.projectDialog.description") }}
            </p>
          </div>
          <button
            type="button"
            @click="closeProjectDialog"
            :disabled="projectDialogSaving"
            :aria-label="$t('ui.actions.closeDialog')"
            class="w-9 h-9 shrink-0 rounded-full text-slate-400 hover:text-white hover:bg-[var(--surface-2)] disabled:opacity-40"
          >
            <i class="fas fa-xmark"></i>
          </button>
        </div>
        <form @submit.prevent="saveProjectDialog">
          <label
            for="project-name-input"
            class="block text-sm font-medium text-slate-200 mb-2"
          >
            {{ $t("ui.projectDialog.nameLabel") }}
          </label>
          <input
            id="project-name-input"
            v-model="projectDialogName"
            type="text"
            maxlength="60"
            required
            autofocus
            autocomplete="off"
            :placeholder="$t('ui.projectDialog.namePlaceholder')"
            :aria-invalid="Boolean(projectDialogError)"
            aria-describedby="project-name-hint"
            @input="projectDialogError = ''"
            class="w-full rounded-xl bg-[var(--surface-2)] border border-[var(--border)] px-4 py-3 text-sm text-slate-100 placeholder:text-slate-600 focus:border-[var(--accent)] focus:outline-none transition"
          />
          <div class="flex items-center justify-between mt-2">
            <p id="project-name-hint" class="text-xs text-slate-500">
              {{ $t("ui.projectDialog.nameHint", { max: faNum(60) }) }}
            </p>
            <span class="text-xs text-slate-500 tabular-nums">
              {{ faNum(projectDialogName.length) }}/{{ faNum(60) }}
            </span>
          </div>
          <p
            v-if="projectDialogError"
            role="alert"
            class="text-sm text-rose-300 mt-3"
          >
            {{ $t(`ui.projectDialog.errors.${projectDialogError}`) }}
          </p>
          <div
            class="flex flex-col-reverse sm:flex-row sm:justify-end gap-2 mt-7"
          >
            <button
              type="button"
              @click="closeProjectDialog"
              :disabled="projectDialogSaving"
              class="btn btn-ghost px-5 py-2.5 text-sm disabled:opacity-50"
            >
              {{ $t("ui.projectDialog.cancel") }}
            </button>
            <button
              type="submit"
              :disabled="!projectDialogName.trim() || projectDialogSaving"
              class="btn btn-primary px-5 py-2.5 text-sm flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <i
                :class="
                  projectDialogSaving
                    ? 'fas fa-spinner fa-spin'
                    : 'fas fa-check'
                "
              ></i>
              {{
                projectDialogSaving
                  ? $t("ui.projectDialog.saving")
                  : projectDialogMode === "rename"
                    ? $t("ui.projectDialog.save")
                    : $t("ui.projectDialog.create")
              }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </transition>
</template>

<script>
import { useOcrView } from "../../composables/useOcrView";

export default {
  setup() {
    return useOcrView();
  },
};
</script>
