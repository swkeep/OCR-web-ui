<template>
  <transition name="modal-fade">
    <div
      v-if="singlePageDialogOpen"
      class="fixed inset-0 z-[120] flex items-center justify-center p-4"
      @keydown.esc.stop.prevent="closeSinglePageDialog"
    >
      <div
        class="absolute inset-0 modal-backdrop"
        @click.self="closeSinglePageDialog"
      ></div>
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="single-page-dialog-title"
        class="relative org-card org-card--b w-full max-w-md p-6 sm:p-7 modal-enter"
      >
        <div class="flex items-start gap-4 mb-6">
          <span
            class="w-11 h-11 shrink-0 rounded-2xl bg-[var(--accent-soft)] text-[var(--accent)] flex items-center justify-center"
          >
            <i class="fas fa-file-circle-plus"></i>
          </span>
          <div class="flex-1 min-w-0">
            <h2 id="single-page-dialog-title" class="text-xl font-bold">
              {{ $t("ui.singlePage.title") }}
            </h2>
            <p class="text-sm text-slate-400 mt-1">
              {{ $t("ui.singlePage.description") }}
            </p>
          </div>
          <button
            type="button"
            @click="closeSinglePageDialog"
            :disabled="singlePageSubmitting"
            :aria-label="$t('ui.actions.closeDialog')"
            class="w-9 h-9 shrink-0 rounded-full text-slate-400 hover:text-white hover:bg-[var(--surface-2)] disabled:opacity-40"
          >
            <i class="fas fa-xmark"></i>
          </button>
        </div>
        <form @submit.prevent="ocrSinglePage">
          <div class="mb-4">
            <span class="block text-sm font-medium text-slate-200 mb-2">
              {{ $t("ui.singlePage.fileLabel") }}
            </span>
            <div
              class="rounded-xl bg-[var(--surface-2)] border border-[var(--border)] px-4 py-3 text-sm text-slate-300 truncate"
              :title="singlePageTarget?.name"
            >
              {{ singlePageTarget?.name }}
            </div>
          </div>
          <label
            for="single-page-number"
            class="block text-sm font-medium text-slate-200 mb-2"
          >
            {{ $t("ui.singlePage.pageLabel") }}
          </label>
          <input
            id="single-page-number"
            v-model.number="singlePageNumber"
            type="number"
            min="1"
            step="1"
            required
            autofocus
            class="w-full rounded-xl bg-[var(--surface-2)] border border-[var(--border)] px-4 py-3 text-sm text-slate-100 focus:border-[var(--accent)] focus:outline-none transition"
          />
          <p class="text-xs text-slate-500 mt-2">
            {{ $t("ui.singlePage.retryHint") }}
          </p>
          <div class="flex flex-col-reverse sm:flex-row sm:justify-end gap-2 mt-7">
            <button
              type="button"
              @click="closeSinglePageDialog"
              :disabled="singlePageSubmitting"
              class="btn btn-ghost px-5 py-2.5 text-sm disabled:opacity-50"
            >
              {{ $t("ui.projectDialog.cancel") }}
            </button>
            <button
              type="submit"
              :disabled="!Number.isInteger(singlePageNumber) || singlePageNumber < 1 || singlePageSubmitting"
              class="btn btn-primary px-5 py-2.5 text-sm flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <i :class="singlePageSubmitting ? 'fas fa-spinner fa-spin' : 'fas fa-play'"></i>
              {{ $t(singlePageSubmitting ? "ui.singlePage.starting" : "ui.singlePage.start") }}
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
