import { defineStore } from "pinia";
import { ref } from "vue";
import request from "@/utils/request";
import { ElMessage } from "element-plus";
import router from "@/router";

export const useUserStore = defineStore("user", () => {
  const accessToken = ref(localStorage.getItem("accessToken"));
  const userInfo = ref({});
  const hasLogin = ref(false);
  const userLogin = async (data) => {
    const { Data, Code, Msg } = await request.post("user/login", data);
    if (Code === 200) {
      accessToken.value = Data;
      localStorage.setItem("accessToken", Data);
      ElMessage.success("登陆成功");
      router.push("/");
    } else {
      ElMessage.error(Msg);
    }
  };
  const userRegister = async (data) => {
    const { Data, Code, Msg } = await request.post("user/register", data);
    if (Code === 200) {
      accessToken.value = Data;
      localStorage.setItem("accessToken", Data);
      ElMessage.success("注册成功");
      router.push("/");
    } else {
      ElMessage.error(Msg);
    }
  };

  const logout = async () => {
    hasLogin.value = false;
    localStorage.clear();
    accessToken.value = undefined;
    ElMessage.warning("请重新登录后再访问");
    router.push("/login");
  };
  const getUserInfo = async () => {
    const { Data } = await request.get("user");
    userInfo.value = Data;
    hasLogin.value = true;
  };
  return {
    userInfo,
    accessToken,
    hasLogin,
    userLogin,
    userRegister,
    getUserInfo,
    logout,
  };
});
