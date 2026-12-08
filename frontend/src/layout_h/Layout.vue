<template>
  <div class="layout">
    <Sidebar />
    <Content />
  </div>
</template>

<script setup>
import Content from "./components/Content.vue";
import Sidebar from "./components/Sidebar.vue";
import { RouterView, useRoute } from "vue-router";
import { computed } from "vue";
const route = useRoute();
const key = computed(() => {
  return route.path + Math.random();
});
</script>

<style lang="scss" scoped>
.layout {
  @apply flex overflow-hidden;
}
</style>
