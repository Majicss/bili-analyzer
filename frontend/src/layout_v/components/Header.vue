<template>
  <div class="header">
    <div class="left">
      <router-link class="brand" to="/">
        <div class="brand-logo">
          <img class="brand-logo" :src="loginLogo" alt="BiliAnalyzer logo" />
        </div>
        <div>
          <p class="brand-name">B站UGC内容洞察实验室</p>
          <p class="brand-sub">BILI ANALYZER</p>
        </div>
      </router-link>
    </div>
    <div class="right">
      <div class="actions">
        <div class="notification">
          <iconify icon="mdi:bell-outline" />
          <span>3</span>
        </div>
        <button class="icon-btn">
          <iconify icon="mdi:cog-outline" />
        </button>
      </div>
      <el-dropdown>
        <span class="dropdown">
          <div class="avatar">
            {{ initials }}
          </div>
          <div class="info">
            <span class="name">{{ userInfo.name }}</span>
            <span class="role">系统管理员</span>
          </div>
          <iconify icon="material-symbols:keyboard-arrow-down" />
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item divided @click="logout">退出登陆</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { useUserStore } from "@/stores/user";
import { storeToRefs } from "pinia";
import { asyncRoutes } from "@/router";
import { useRouter, useRoute } from "vue-router";
import { ref } from "vue";
import loginLogo from "@/assets/login-logo.png";

const VITE_SITE_NAME = import.meta.env.VITE_SITE_NAME;
const { userInfo } = storeToRefs(useUserStore());
const { logout } = useUserStore();
const route = useRoute();
const router = useRouter();
const routes = computed(() => asyncRoutes.filter((v) => !v.meta || !v.meta.hidden));
const keyword = ref(route.query.keyword || "");
const initials = computed(() => userInfo.value?.name?.slice(0, 1)?.toUpperCase() || "U");
</script>

<style lang="scss" scoped>
.header {
  --header-height: 80px;
  background: #fff;
  padding: 18px 26px;
  @apply flex items-center justify-between gap-12px;
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 1000;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.left {
  @apply flex items-center gap-18px;
  flex: 1;
}

.brand {
  @apply flex items-center gap-12px min-w-max;
}

.brand-logo {
  width: 48px;
  height: 48px;
  border-radius: 16px;
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  box-shadow: inset 0 2px 6px rgba(255, 255, 255, 0.2);
}

.brand-name {
  font-weight: 700;
  color: #2f3e47;
  font-size: 18px;
  letter-spacing: 0;
}

.brand-sub {
  font-size: 12px;
  color: #7b8ba5;
  letter-spacing: 0.4em;
}

.navs {
  @apply flex items-center gap-10px flex-1;
}

.nav {
  border-radius: 999px;
  padding: 8px 16px;
  display: flex;
  align-items: center;
  gap: 6px;
  color: #5c6c7d;
  background: rgba(66, 93, 95, 0.08);
  transition: all 0.2s;
}

.nav.active,
.nav:hover {
  background: linear-gradient(120deg, #425d5f, #5f7d8c);
  color: white;
}

.right {
  @apply flex items-center gap-14px;
}

.actions {
  @apply flex items-center gap-14px;
  flex: 1;
}

.search-box {
  @apply flex items-center gap-10px;
  border-radius: 999px;
  border: 1px solid rgba(66, 93, 95, 0.1);
  background: #f8fafb;
  padding: 8px 16px;
  flex: 1;
}

.search-box input {
  border: none;
  outline: none;
  background: transparent;
  width: 100%;
}

.pill-btn {
  background: linear-gradient(120deg, #425d5f, #5f7d8c);
  color: white;
  border-radius: 999px;
  padding: 10px 18px;
  display: flex;
  align-items: center;
  gap: 6px;
  box-shadow: 0 12px 25px rgba(66, 93, 95, 0.25);
}

.notification {
  width: 44px;
  height: 44px;
  border-radius: 14px;
  border: 1px solid rgba(66, 93, 95, 0.12);
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
}

.notification span {
  position: absolute;
  top: -6px;
  right: -4px;
  background: #faa943;
  color: white;
  border-radius: 999px;
  font-size: 11px;
  padding: 2px 6px;
}

.icon-btn {
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: linear-gradient(135deg, #faa943, #f08b2a);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 12px 25px rgba(250, 169, 67, 0.3);
}

.dropdown {
  @apply flex items-center gap-12px cursor-pointer;
  background: rgba(66, 93, 95, 0.08);
  border-radius: 24px;
  padding: 6px 18px;
}

.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: #425d5f;
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
}

.info {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.info .name {
  font-weight: 600;
  color: #2f3e47;
}

.info .role {
  font-size: 12px;
  color: #7b8ba5;
}

:deep(.el-dropdown-menu__item) {
  &:hover,
  &:focus {
    background-color:rgb(249, 240, 215) !important;
    color: #faa943 !important;
  }
  
  &:not(.is-disabled):focus {
    background-color: rgb(249, 240, 215) !important;
    color:  #faa943 !important;
  }
}
</style>
