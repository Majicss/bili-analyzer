<template>
  <div class="header">
    <iconify
      icon="icon-park:menu-fold"
      class="w-20px h-20px cursor-pointer"
      v-if="!fold"
      @click="fold = !fold"
    />
    <iconify
      v-else
      icon="icon-park:menu-unfold"
      class="w-20px h-20px cursor-pointer"
      @click="fold = !fold"
    />
    <el-dropdown>
      <span class="dropdown">
        <span>
          {{ userInfo.name }}
        </span>
        <iconify
          icon="material-symbols:keyboard-arrow-down"
          class="w-20px h-20px"
        />
      </span>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item divided @click="logout">退出登陆</el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
  </div>
</template>

<script setup>
import { useLayoutStore } from "@/stores/layout";
import { useUserStore } from "@/stores/user";
import { storeToRefs } from "pinia";

const { fold } = storeToRefs(useLayoutStore());
const { userInfo } = storeToRefs(useUserStore());
const { logout } = useUserStore();
</script>
<style lang="scss" scoped>
.header {
  @apply w-full bg-white h-[var(--header-min-height)] shadow flex items-center justify-between px-10px;
  .dropdown {
    @apply text-orange-500 hover:text-orange-700 cursor-pointer mr-10px flex items-center gap-2px;
  }
}
</style>
