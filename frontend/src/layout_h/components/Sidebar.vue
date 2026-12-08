<template>
  <div class="sidebar">
    <div class="logo" v-if="!fold">
      <h1 class="site_name">{{ VITE_SITE_NAME }}</h1>
    </div>
    <div class="items">
      <div
        class="item"
        :class="{ active: route.name === i.children[0].name }"
        v-for="i in routes"
        :key="i.name"
        @click="router.push({ name: i.children[0].name })"
      >
        <iconify :icon="i.children[0].meta.icon" class="w-20px h-20px" />
        <span class="title" v-if="!fold">{{ i.children[0].meta.title }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useLayoutStore } from "@/stores/layout";
import { storeToRefs } from "pinia";

import { asyncRoutes } from "@/router";
import { useRouter, useRoute } from "vue-router";
import { computed } from "vue";
const route = useRoute();
const router = useRouter();
const { fold } = storeToRefs(useLayoutStore());
const width = computed(() => {
  return fold.value ? "50px" : "240px";
});
const justify = computed(() => {
  return fold.value ? "center" : "unset";
});
const routes = computed(() => {
  return asyncRoutes.filter((v) => !v.meta || !v.meta.hidden);
});
</script>

<style lang="scss" scoped>
.sidebar {
  @apply h-screen bg-orange-400  text-white transition-all flex-shrink-0;
  width: v-bind(width);
  .logo {
    @apply my-20px;
    .site_name {
      @apply text-lg text-center font-bold;
    }
  }
  .items {
    @apply flex flex-col;
    .item {
      @apply cursor-pointer py-20px px-10px transition-all flex gap-10px;
      justify-content: v-bind(justify);
      &:hover {
        @apply bg-orange-600;
        .title {
          @apply ml-10px;
        }
      }
      &.active {
        @apply bg-orange-600;
      }
      .title {
        @apply block transition-all duration-400;
      }
    }
  }
}
</style>
