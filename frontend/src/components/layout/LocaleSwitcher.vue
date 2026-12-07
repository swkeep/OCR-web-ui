<template>
<label
    class="fixed top-3 right-4 z-[110] text-xs text-slate-400 flex items-center gap-2"
  >
    <span id="locale-label">{{ $t("ui.language") }}</span>
    <select
      id="locale-select"
      class="rounded-lg bg-[var(--surface-2)] border border-[var(--border)] px-2 py-1 text-slate-200"
      :value="locale"
      v-on:change="setUiLocale"
      :aria-label="$t('ui.language')"
    >
      <option value="en">{{ $t("ui.localeEn") }}</option>
      <option value="fa">{{ $t("ui.localeFa") }}</option>
    </select>
  </label>
</template>

<script>
import { storeToRefs } from "pinia";
import { useLocaleStore } from "../../stores/locale";
export default {
  setup() {
    const localeStore = useLocaleStore();
    const { locale } = storeToRefs(localeStore);
    function setUiLocale(event) {
      localeStore.setLocale(event.target.value);
    }
    return { locale, setUiLocale };
  },
};
</script>
