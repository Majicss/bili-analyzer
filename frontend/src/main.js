import { createApp } from "vue";
import { createPinia } from "pinia";
import ElementPlus from "element-plus";
import * as ElementPlusIconsVue from "@element-plus/icons-vue";
import zhCn from "element-plus/dist/locale/zh-cn.mjs";
import "element-plus/dist/index.css";
import mixin from "./mixins";
import { Icon } from "@iconify/vue";

import App from "./App.vue";
import router from "./router";

import "./assets/css/main.css";
import "virtual:windi.css";
import SrcDirective from "@/directives/src";
import VueEcharts from "@/components/VueEcharts/index.vue";

const app = createApp(App);
app.mixin(mixin);
app.use(createPinia());
app.use(router);
app.use(ElementPlus, {
  locale: zhCn,
});
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component);
}
app.component("VueEcharts", VueEcharts);
app.component("Iconify", Icon);
app.mount("#app");
