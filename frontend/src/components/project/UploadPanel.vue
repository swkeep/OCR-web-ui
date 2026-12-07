<template>
<section class="org-card p-6 md:p-7 fade-up">
          <h2 class="text-lg font-bold flex items-center gap-2 mb-4">
            <span
              class="w-3 h-3 rounded-full bg-[var(--accent)] inline-block"
            ></span>
            {{ $t("ui.m016") }}
          </h2>
          <div
            v-if="!uploading &amp;&amp; !isRunning"
            class="dropzone px-6 py-10 text-center select-none"
            role="button"
            tabindex="0"
            :aria-label="$t('ui.m017')"
            :class="{ drag: dragActive }"
            @click="fileInput.click()"
            @keydown.enter.prevent="fileInput.click()"
            @keydown.space.prevent="fileInput.click()"
            @dragover.prevent="dragActive = true"
            @dragleave.prevent="dragActive = false"
            @drop.prevent="onDrop"
          >
            <input
              ref="fileInput"
              type="file"
              accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
              multiple=""
              class="hidden"
              @change="onInput"
            />
            <div class="text-4xl text-slate-500 mb-3">
              <i class="fas fa-cloud-arrow-up"></i>
            </div>
            <div class="text-sm text-slate-300 font-medium">
              {{ $t("ui.m017") }}
            </div>
            <div class="text-xs text-slate-500 mt-1.5">
              {{ $t("ui.runtime.uploadHint", { max: faNum(25) }) }}
            </div>
          </div>
          <div v-if="selectedFiles.length" class="mt-4">
            <div
              class="flex items-center justify-between mb-2 px-1 flex-wrap gap-2"
            >
              <span class="chip">
                <i class="fas fa-files"></i> {{ faNum(selectedFiles.length) }}
                {{ $t("ui.m009") }} — {{ faNum(mb(totalSize)) }}
                {{ $t("ui.m115") }}
              </span>
              <div class="flex items-center gap-2">
                <button
                  v-if="!uploading &amp;&amp; canUpload"
                  @click="startUpload"
                  class="btn btn-primary px-4 py-2 text-xs flex items-center gap-1.5"
                >
                  <i class="fas fa-upload"></i> {{ $t("ui.m019") }}
                </button>
                <button
                  v-if="!uploading"
                  @click="selectedFiles = []"
                  :aria-label="$t('ui.m020')"
                  class="text-xs text-slate-500 hover:text-rose-400 transition"
                >
                  <i class="fas fa-trash-can ml-1"></i> {{ $t("ui.m020") }}
                </button>
              </div>
            </div>
            <div
              class="space-y-1.5 max-h-64 md:max-h-72 overflow-y-auto scroll-slim pr-1"
            >
              <div
                v-for="(f, idx) in selectedFiles"
                :key="idx"
                class="file-row px-3 py-2 flex items-center gap-3"
                :class="{ 'border-rose-500/25': f.status === 'error' || f.dup }"
              >
                <span
                  class="w-9 h-9 rounded-xl overflow-hidden flex items-center justify-center shrink-0 bg-[var(--surface-2)] text-slate-400"
                >
                  <img
                    v-if="f.preview"
                    :src="f.preview"
                    class="w-full h-full object-cover"
                  />
                  <i v-else="" class="fas fa-file-pdf text-rose-300"></i>
                </span>
                <div class="flex-1 min-w-0">
                  <div class="text-sm font-medium truncate">{{ f.name }}</div>
                  <div class="text-xs text-slate-500 mt-0.5">
                    {{ faNum(mb(f.size)) }} {{ $t("ui.m115") }}
                  </div>
                  <div
                    v-if="f.error"
                    class="text-xs text-rose-300/90 mt-0.5"
                  >
                    {{ fileErrorText(f) }}
                  </div>
                </div>
                <span v-if="f.dup" class="chip shrink-0 badge-processing">
                  <i class="fas fa-copy"></i> {{ $t("ui.m021") }}
                </span>
                <span
                  v-else-if="uploading"
                  :class="[
                    'chip shrink-0',
                    f.uploadState === 'sent'
                      ? 'badge-success'
                      : f.uploadState === 'error'
                        ? 'badge-error'
                        : 'badge-processing',
                  ]"
                >
                  <i
                    :class="
                      f.uploadState === 'sent'
                        ? 'fas fa-circle-check'
                        : f.uploadState === 'error'
                          ? 'fas fa-circle-xmark'
                          : 'fas fa-clock'
                    "
                  ></i>
                  {{
                    $t(
                      f.uploadState === "sent"
                        ? "ui.m022"
                        : f.uploadState === "error"
                          ? "ui.m023"
                          : f.uploadState === "sending"
                            ? "ui.m024"
                            : "ui.m025",
                    )
                  }}
                </span>
                <span
                  v-else=""
                  :class="[
                    'chip shrink-0',
                    f.status === 'error' ? 'badge-error' : 'badge-success',
                  ]"
                >
                  <i
                    :class="
                      f.status === 'error'
                        ? 'fas fa-circle-xmark'
                        : 'fas fa-circle-check'
                    "
                  ></i>
                  {{
                    $t(f.status === "error" ? "ui.m026" : "ui.m027")
                  }}
                </span>
                <button
                  @click="removeSelected(idx)"
                  :aria-label="
                    $t('ui.actions.removeSelected', { name: f.name })
                  "
                  :title="$t('ui.actions.removeSelected', { name: f.name })"
                  :disabled="uploading"
                  class="text-slate-500 hover:text-rose-400 transition text-sm shrink-0 disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  <i class="fas fa-xmark"></i>
                </button>
              </div>
            </div>
            <div
              v-if="dupCount > 0"
              class="mt-2 text-xs text-amber-300/90 flex items-center gap-1.5"
            >
              <i class="fas fa-circle-info"></i> {{ faNum(dupCount) }}
              {{ $t("ui.m118") }}
            </div>
          </div>
          <div v-if="uploading" class="mt-5">
            <div class="flex items-center justify-between text-xs mb-2">
              <span class="text-slate-300 flex items-center gap-2">
                <i class="fas fa-upload fa-fw text-[var(--accent)]"></i>
                {{ $t("ui.m029") }}
              </span>
              <span class="text-slate-500 tabular-nums"
                >{{ faNum(uploadPct) }}{{ $t("ui.m166") }}</span
              >
            </div>
            <div
              class="h-2 rounded-full bg-[var(--surface-2)] overflow-hidden"
              role="progressbar"
              :aria-valuenow="uploadPct"
              aria-valuemin="0"
              aria-valuemax="100"
              :aria-label="$t('ui.progress.upload')"
            >
              <div
                class="h-full rounded-full bg-[var(--accent)] transition-all duration-300"
                :style="{ width: uploadPct + '%' }"
              ></div>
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
