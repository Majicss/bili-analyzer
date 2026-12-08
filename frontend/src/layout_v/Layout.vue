<template>
  <div>
    <Content />
    <Backtop />
  </div>
</template>

<script setup>
import { RouterView, useRoute } from "vue-router";
import Backtop from "./components/Backtop.vue";
import { computed } from "vue";
import Content from "./components/Content.vue";
const route = useRoute();
</script>
