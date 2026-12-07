import { createApp } from "vue";
import { createPinia } from "pinia";
import "@fontsource-variable/vazirmatn";
import "@fortawesome/fontawesome-free/css/all.min.css";
import App from "./App.vue";
import { i18n } from "./i18n";
import "./style.css";

createApp(App).use(createPinia()).use(i18n).mount("#app");
