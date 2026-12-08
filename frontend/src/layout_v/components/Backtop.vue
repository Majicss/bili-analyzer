<template>
  <div @click="backToTop" v-show="visible"
    class="backtop rounded bg-lime-400 hover:bg-lime-600 cursor-pointer flex justify-center items-center w-40px h-40px opacity-70">
    <iconify icon="bxs:to-top" class="text-white w-20px h-20px" />
  </div>
</template>

<script setup>
import { ref } from "vue";
const props = defineProps({
  scrollSpeed: {
    type: Number,
    default: 20,
  },
  scrollStep: {
    type: Number,
    default: 200,
  },
  visibleHeight: {
    type: Number,
    default: 200,
  },
  right: {
    type: String,
    default: "40px",
  },
  bottom: {
    type: String,
    default: "40px",
  },
});
const visible = ref(false);
window.addEventListener("scroll", () => {
  let scrollTop = document.documentElement.scrollTop || document.body.scrollTop;
  visible.value = scrollTop >= props.visibleHeight;
});
const backToTop = () => {
  const it = setInterval(() => {
    let scrollTop =
      document.documentElement.scrollTop || document.body.scrollTop;
    scrollTop -= props.scrollStep;
    if (scrollTop > 0) {
      window.scrollTo(0, scrollTop);
    } else {
      clearInterval(it);
      window.scrollTo(0, 0);
    }
  }, props.scrollSpeed);
};
</script>

<style lang="scss" scoped>
.backtop {
  position: fixed;
  bottom: v-bind(bottom);
  right: v-bind(right);
}
</style>
