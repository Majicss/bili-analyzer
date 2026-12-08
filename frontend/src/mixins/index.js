export default {
  data() {
    return {
      VITE_SITE_NAME: import.meta.env.VITE_SITE_NAME,
      VITE_MEDIA_BASE_URL: import.meta.env.VITE_MEDIA_BASE_URL,
    };
  },
  methods: {
    vsrc(url) {
      return this.VITE_MEDIA_BASE_URL + url;
    },
  },
};
