import { createI18n } from "vue-i18n";
import en from "./locales/en.json";
import fa from "./locales/fa.json";

function getInitialLocale() {
  try {
    return localStorage.getItem("ocr_ui_locale") === "fa" ? "fa" : "en";
  } catch {
    return "en";
  }
}

export const i18n = createI18n({
  legacy: false,
  globalInjection: true,
  locale: getInitialLocale(),
  fallbackLocale: "en",
  messages: { en, fa },
});
