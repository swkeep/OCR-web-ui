<template>
<main>
  <ProjectHeader />
  <div class="grid grid-cols-1 lg:grid-cols-5 gap-6">
    <div class="lg:col-span-3 space-y-6">
      <UploadPanel />
      <ProjectFilesPanel />
    </div>
    <div class="lg:col-span-2 space-y-6">
      <ProcessingCard />
      <FailedFilesPanel />
      <QuickActions />
    </div>
  </div>
  <SinglePageOcrDialog />
</main>
</template>

<script>
import ProjectHeader from "../components/project/ProjectHeader.vue";
import UploadPanel from "../components/project/UploadPanel.vue";
import ProjectFilesPanel from "../components/project/ProjectFilesPanel.vue";
import ProcessingCard from "../components/project/ProcessingCard.vue";
import FailedFilesPanel from "../components/project/FailedFilesPanel.vue";
import QuickActions from "../components/project/QuickActions.vue";
import SinglePageOcrDialog from "../components/project/SinglePageOcrDialog.vue";
export default {
  components: { ProjectHeader, UploadPanel, ProjectFilesPanel, ProcessingCard, FailedFilesPanel, QuickActions, SinglePageOcrDialog },
};
</script>
