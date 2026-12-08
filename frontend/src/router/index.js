import {
  createRouter,
  createWebHashHistory,
  createWebHistory,
} from "vue-router";
//import Layout from "@/layout_h/Layout.vue";
import Layout from "@/layout_v/Layout.vue";
import { useUserStore } from "@/stores/user";
import request from "@/utils/request";

export const asyncRoutes = [
  {
    path: "/",
    component: Layout,
    children: [
      {
        path: "index",
        name: "search",
        component: () => import("@/views/Search/index.vue"),
        meta: {
          title: "视频分析",
          icon: "material-symbols:home-outline",
        },
      },
    ],
  },
  {
    path: "/",
    component: Layout,
    children: [
      {
        path: "analyse",
        name: "analyse",
        component: () => import("@/views/Analyse/index.vue"),
        meta: {
          title: "视频分析",
          icon: "material-symbols:home-outline",
        },
      },
    ],
  },
  {
    path: "/",
    component: Layout,
    children: [
      {
        path: "violence",
        name: "violence",
        component: () => import("@/views/ViolenceDetection/index.vue"),
        meta: {
          title: "语言暴力检测",
          icon: "material-symbols:security-outline",
        },
      },
    ],
  },
  {
    path: "/",
    component: Layout,
    children: [
      {
        path: "reports",
        name: "reports",
        component: () => import("@/views/ReportHub/index.vue"),
        meta: {
          title: "报告中心",
          icon: "mdi:file-document-multiple-outline",
        },
      },
    ],
  },
  {
    path: "/",
    component: Layout,
    children: [
      {
        path: "report",
        name: "report",
        component: () => import("@/views/Report/index.vue"),
        meta: {
          title: "数据聚合报告",
          icon: "mdi:file-chart-outline",
        },
      },
    ],
  },
  {
    path: "/",
    component: Layout,
    children: [
      {
        path: "report-template",
        name: "report-template",
        component: () => import("@/views/ReportTemplate/index.vue"),
        meta: {
          title: "模板叙事报告",
          icon: "mdi:text-box-multiple-outline",
        },
      },
    ],
  },
];

const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior(to, from, savedPosition) {
    // 始终滚动到顶部
    return { top: 0 };
  },
  routes: [
    {
      path: "/",
      redirect: "/login",
      name: "root",
      component: Layout,
    },
    {
      path: "/login",
      component: () => import("@/views/User/login.vue"),
      name: "login",
      meta: {
        title: "登录",
      },
    },
    {
      path: "/register",
      component: () => import("@/views/User/register.vue"),
      name: "register",
      meta: {
        title: "注册",
      },
    },
    ...asyncRoutes,
  ],
});

const whiteList = ["/login", "/register"];

router.beforeEach(async (to, from, next) => {
  const { path } = to;
  const { accessToken, hasLogin, getUserInfo } = useUserStore();
  // 已经登录时访问登录页，自动跳到首页
  if (path === "/login" && accessToken) {
    next("/index");
    return;
  }
  if (whiteList.includes(path)) {
    next();
    return;
  }
  if (!accessToken) {
    next("/login");
    return;
  }
  if (!hasLogin) {
    await getUserInfo();
  }
  next();
});

router.afterEach(async (to, from, failure) => {
  const { title } = to.meta;
  if (title) {
    document.title = title + " - " + import.meta.env.VITE_SITE_NAME;
  } else {
    document.title = import.meta.env.VITE_SITE_NAME;
  }
});
export default router;
