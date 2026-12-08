<template>
  <div class="content">
    <Header />
    <div class="main">
      <RouterView #default="{ Component }" :key="key">
        <transition name="slide-fade">
          <component :is="Component" />
        </transition>
      </RouterView>
    </div>
  </div>
</template>

<script setup>
import { RouterView } from "vue-router";
import Header from "./Header.vue";
import { computed } from "vue";
import { useRoute } from "vue-router";
const route = useRoute();
const key = computed(() => {
  return route.fullPath;
});
</script>

<style lang="scss" scoped>
.content {
  @apply flex-grow;
  padding-top: 80px; // Header height

  .main {
    min-height: calc(100vh - 80px);
    overflow-y: auto;
  }
}
</style>

<style>
.slide-fade-enter-active {
  transition: all 0.3s ease-out;
}

.slide-fade-leave-active {
  transition: all 0.3s cubic-bezier(1, 0.5, 0.8, 1);
}

.slide-fade-enter-from,
.slide-fade-leave-to {
  transform: translateX(20px);
  opacity: 0;
}
</style>
