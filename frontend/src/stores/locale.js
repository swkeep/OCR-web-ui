import { defineStore } from "pinia";
import { ref } from "vue";

function storedLocale() {
  try {
    return localStorage.getItem("ocr_ui_locale") === "fa" ? "fa" : "en";
  } catch {
    return "en";
  }
}

export const useLocaleStore = defineStore("locale", () => {
  const locale = ref(storedLocale());

  function setLocale(value) {
    locale.value = value === "fa" ? "fa" : "en";
    try {
      localStorage.setItem("ocr_ui_locale", locale.value);
    } catch {
      // The current session still changes locale when storage is unavailable.
    }
  }

  return { locale, setLocale };
});
