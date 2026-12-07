<template>
<main>

    <header class="flex items-center justify-between gap-3 mb-8 flex-wrap">
      <div>
        <h1 class="text-2xl md:text-3xl font-black page-title">
          {{ $t("ui.m001") }}
        </h1>
        <p class="text-sm text-slate-500 mt-1">{{ $t("ui.m002") }}</p>
      </div>
      <button
        @click="createProject"
        class="btn btn-primary px-6 py-3 text-sm flex items-center gap-2"
      >
        <i class="fas fa-plus"></i> {{ $t("ui.m003") }}
      </button>
    </header>
    <div
      v-if="loadingProjects"
      class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4"
    >
      <div v-for="n in 6" :key="'ps' + n" class="org-card p-5">
        <div class="flex items-start justify-between mb-4">
          <span class="w-11 h-11 rounded-2xl shimmer"></span>
          <span class="w-8 h-8 rounded-full shimmer"></span>
        </div>
        <div class="h-4 w-2/3 rounded shimmer mb-3"></div>
        <div class="h-3 w-full rounded shimmer"></div>
      </div>
    </div>
    <template v-else-if="projects.length">
      <div class="flex items-center justify-between gap-3 mb-4 flex-wrap">
        <div class="relative flex-1 min-w-[200px] max-w-sm">
          <i
            class="fas fa-magnifying-glass absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-500 text-sm"
          ></i>
          <input
            v-model="projectQuery"
            type="text"
            class="w-full rounded-xl bg-[var(--surface-2)] border border-[var(--border)] px-4 py-2.5 pr-10 text-sm text-slate-200 placeholder:text-slate-600 focus:border-[var(--accent)] focus:outline-none transition"
            :placeholder="$t('ui.m004')"
          />
        </div>
        <span class="text-xs text-slate-500"
          >{{ faNum(filteredProjects.length) }} {{ $t("ui.m114") }}</span
        >
        <span
          v-if="refreshing"
          class="text-xs text-slate-600 flex items-center gap-1.5"
        >
          <i class="fas fa-circle-notch fa-spin"></i> {{ $t("ui.m014") }}
        </span>
      </div>
      <div
        v-if="filteredProjects.length"
        class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4"
        dir="ltr"
      >
        <ProjectCard
          v-for="project in visibleProjects"
          :key="project.id"
          :project="project"
        />
      </div>
      <div v-else="" class="org-card p-16 text-center text-slate-500">
        <i class="fas fa-magnifying-glass text-4xl mb-3 text-slate-600"></i>
        <p class="text-sm">{{ $t("ui.m005") }}</p>
      </div>
      <div
        v-if="projectPageCount > 1"
        class="flex items-center justify-center gap-1.5 mt-6"
      >
        <button
          @click="projectPage = Math.max(1, projectPage - 1)"
          :disabled="projectPage <= 1"
          class="pager-btn"
        >
          <i
            :class="uiLocale === 'fa' ? 'fas fa-chevron-right text-xs' : 'fas fa-chevron-left text-xs'"
          ></i>
        </button>
        <button
          v-for="n in projectPageCount"
          :key="'pg' + n"
          @click="projectPage = n"
          :class="['pager-btn', n === projectPage ? 'pager-btn-active' : '']"
        >
          {{ faNum(n) }}
        </button>
        <button
          @click="projectPage = Math.min(projectPageCount, projectPage + 1)"
          :disabled="projectPage >= projectPageCount"
          class="pager-btn"
        >
          <i
            :class="uiLocale === 'fa' ? 'fas fa-chevron-left text-xs' : 'fas fa-chevron-right text-xs'"
          ></i>
        </button>
      </div>
    </template>
    <div v-else="" class="org-card p-16 text-center text-slate-500">
      <i class="fas fa-folder-plus text-5xl mb-3 text-slate-600"></i>
      <p class="text-sm">{{ $t("ui.m006") }}</p>
      <p class="text-xs mt-1 text-slate-600">{{ $t("ui.m007") }}</p>
    </div>
  
</main>
</template>

<script>
import { useOcrView } from "../composables/useOcrView";
import ProjectCard from "../components/projects/ProjectCard.vue";

export default {
  components: { ProjectCard },
  setup() {
    return useOcrView();
  },
};
</script>
