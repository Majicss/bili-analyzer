export default {
  mounted(el, binding, vnode, prevVnode) {
    el.src = import.meta.env.VITE_MEDIA_BASE_URL + binding.value;
  },
};
