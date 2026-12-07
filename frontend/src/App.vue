<template>
<LocaleSwitcher />
  <ToastRegion />
  <ProjectsView v-if="view === 'projects'" />
  <ProjectView v-else />
  <ProjectDialog />
  <DownloadSuccessModal />
</template>

<script>
import { watch } from "vue";
import { storeToRefs } from "pinia";
import { useOcrStore } from "./stores/ocr";
import { useLocaleStore } from "./stores/locale";
import { i18n } from "./i18n";
import LocaleSwitcher from "./components/layout/LocaleSwitcher.vue";
import ToastRegion from "./components/layout/ToastRegion.vue";
import ProjectsView from "./views/ProjectsView.vue";
import ProjectView from "./views/ProjectView.vue";
import ProjectDialog from "./components/projects/ProjectDialog.vue";
import DownloadSuccessModal from "./components/projects/DownloadSuccessModal.vue";
export default {
  components: { LocaleSwitcher, ToastRegion, ProjectsView, ProjectView, ProjectDialog, DownloadSuccessModal },
  setup() {
    const { view } = storeToRefs(useOcrStore());
    const { locale } = storeToRefs(useLocaleStore());
    watch(locale, (value) => {
      i18n.global.locale.value = value;
      document.documentElement.lang = value;
      document.documentElement.dir = value === "fa" ? "rtl" : "ltr";
      document.title = i18n.global.t("ui.pageTitle");
    }, { immediate: true });
    return { view };
  },
};
</script>
