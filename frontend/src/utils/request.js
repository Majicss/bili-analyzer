import axios from "axios";
import { useUserStore } from "@/stores/user";
// create an axios instance
const service = axios.create({
  baseURL: import.meta.env.VITE_APP_BASE_API,
  timeout: 1200000, // 暴力检测可能需要较长时间，设置为120秒
});

service.interceptors.request.use(
  (config) => {
    const { accessToken } = useUserStore();
    if (accessToken) {
      config.headers["access-token"] = accessToken;
    }
    return config;
  },
  (error) => {
    console.log(error);
    return Promise.reject(error);
  }
);

service.interceptors.response.use(
  (response) => {
    return response.data;
  },
  (error) => {
    return Promise.reject(error);
  }
);

export default service;
