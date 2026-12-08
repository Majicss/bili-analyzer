<template>
  <div class="dashboard">
    <main class="content">
      <section class="link-panel">
        <div>
          <h2>粘贴 B 站链接，开始弹幕与评论洞察</h2>
          <p>系统会自动抓取弹幕和评论，并生成多维度可视化报表。</p>
          <p class="report-hint">
            需要导出报告？
            <router-link class="report-link" to="/reports">打开「报告中心」</router-link>
            （数据聚合 / 模板叙事，支持 PDF、Markdown、JSON）
          </p>
        </div>
        <div class="link-input">
          <input
            type="text"
            v-model="link"
            placeholder="https://www.bilibili.com/video/BV1ua411p7iA/"
          />
          <button @click="doAnalyse">开始分析</button>
        </div>
      </section>

      <section class="cards">
        <article v-for="card in summaryCards" :key="card.label" class="summary-card">
          <div class="icon-wrapper" :class="card.color">
            <iconify :icon="card.icon" />
          </div>
          <p class="value">
            {{ card.suffix ? `${card.value}${card.suffix}` : card.value.toLocaleString() }}
          </p>
          <p class="label">{{ card.label }}</p>
        </article>
      </section>

      <DetectionRecordsPanel ref="recordsPanelRef" />
    </main>
  </div>
</template>

<script setup>
import { computed, ref, onMounted, watch, nextTick } from "vue";
import { useRouter } from "vue-router";
import request from "@/utils/request";
import DetectionRecordsPanel from "@/components/DetectionRecordsPanel.vue";

const router = useRouter();
const recordsPanelRef = ref(null);
const link = ref("");
const userName = ref("管理员");
const initials = computed(() => userName.value.slice(0, 1).toUpperCase());

// 统计数据
const summaryCards = ref([
  { label: "视频总数", value: 0, icon: "mdi:video", color: "mint" },
  { label: "弹幕总数", value: 0, icon: "mdi:progress-clock", color: "accent" },
  { label: "评论总数", value: 0, icon: "mdi:comment-text-multiple-outline", color: "mint" },
  { label: "风险弹幕", value: 0, icon: "mdi:alert-circle-outline", color: "danger" },
  { label: "风险评论", value: 0, icon: "mdi:comment-alert-outline", color: "danger" },
  { label: "综合风险比例", value: 0, suffix: "%", icon: "mdi:timer-sand", color: "peach" },
]);

// 获取统计数据
const fetchStatistics = async () => {
  try {
    const response = await request.get("get_statistics");
    console.log("统计数据响应:", response);
    
    // 兼容不同的响应格式
    // JsonResponse 直接返回数据，axios 拦截器会返回 response.data
    const data = response.Data || response;
    console.log("解析后的数据:", data);
    
    if (data && (data.video_count !== undefined || data.video_count === 0)) {
      summaryCards.value = [
        { label: "视频总数", value: data.video_count || 0, icon: "mdi:video", color: "mint" },
        { label: "弹幕总数", value: data.total_danmaku || 0, icon: "mdi:progress-clock", color: "accent" },
        { label: "评论总数", value: data.total_comments || 0, icon: "mdi:comment-text-multiple-outline", color: "mint" },
        { label: "风险弹幕", value: data.violence_danmaku || 0, icon: "mdi:alert-circle-outline", color: "danger" },
        { label: "风险评论", value: data.violence_comments || 0, icon: "mdi:comment-alert-outline", color: "accent" },
        { label: "综合风险比例", value: data.risk_ratio || 0, suffix: "%", icon: "mdi:timer-sand", color: "peach" },
      ];
      console.log("更新后的卡片数据:", summaryCards.value);
    } else {
      console.error("获取统计数据失败: 数据格式不正确", response);
    }
  } catch (error) {
    console.error("获取统计数据时出错:", error);
    // 出错时保持默认值 0
  }
};

const refreshDashboard = () => {
  fetchStatistics();
  recordsPanelRef.value?.resetPaginationAndFetch?.();
};

// 页面加载时获取统计数据（nextTick 确保检测记录子组件 ref 已就绪）
onMounted(async () => {
  await nextTick();
  refreshDashboard();
});

const doAnalyse = () => {
  const result = link.value.match(/https:\/\/www\.bilibili\.com\/video\/([a-zA-Z0-9]+)/);
  if (!result) {
    alert("不是正确的 B 站视频链接，请重新输入");
  } else {
    localStorage.setItem("link", link.value);
    router.push("/analyse");
  }
};

watch(
  () => router.currentRoute.value.path,
  async (newPath) => {
    if (newPath === "/index" || newPath === "/") {
      await nextTick();
      refreshDashboard();
    }
  }
);
</script>
<style lang="scss" scoped>
.dashboard {
  --deep: #425d5f;
  --soft: #bacacb;
  --paper: #f8f7f2;
  --accent: #faa943;
  --accent-dark: #f08b2a;
  --bg: #f7f6f1;
  --text: #2f3e47;
  min-height: calc(100vh - 80px);
  grid-template-columns: 260px 1fr;
}


.content {
  background: var(--bg);
  padding: 32px 40px;
  display: flex;
  flex-direction: column;
  gap: 32px;
}

.topbar {
  gap: 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: white;
  border-radius: 24px;
  padding: 18px 26px;
  box-shadow: 0 20px 45px rgba(66, 93, 95, 0.08);
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.platform-logo {
  width: 48px;
  height: 48px;
  border-radius: 16px;
  background: linear-gradient(135deg, var(--deep), #2b5f70);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  box-shadow: inset 0 2px 6px rgba(255, 255, 255, 0.2);
}

.platform-name {
  font-size: 18px;
  font-weight: 700;
  color: var(--text);
}

.platform-sub {
  font-size: 12px;
  color: #7b8ba5;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.search-box {
  background: white;
  border-radius: 32px;
  padding: 10px 20px;
  width: 420px;
  display: flex;
  align-items: center;
  gap: 10px;
  border: 1px solid #e5e9f2;
}

.search-box input {
  border: none;
  outline: none;
  width: 100%;
}

.user-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 14px;
  border-radius: 18px;
  background: rgba(66, 93, 95, 0.08);
}

.user-info {
  line-height: 1.2;
}

.user-info .name {
  font-weight: 600;
  color: var(--text);
}

.user-info .role {
  font-size: 12px;
  color: #7b8ba5;
}

.icon-only {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: rgba(66, 93, 95, 0.08);
  display: flex;
  align-items: center;
  justify-content: center;
}

.icon-only.settings {
  background: linear-gradient(135deg, var(--accent), var(--accent-dark));
  color: white;
}
.search-box input {
  border: none;
  outline: none;
  width: 100%;
}

.actions {
  display: flex;
  align-items: center;
  gap: 16px;
}

.pill-btn {
  background: linear-gradient(120deg, var(--deep), var(--soft));
  color: white;
  border-radius: 999px;
  padding: 10px 18px;
  display: flex;
  align-items: center;
  gap: 8px;
  box-shadow: 0 10px 20px rgba(13, 71, 161, 0.25);
}

.icon-btn {
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: white;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  border: 1px solid #e5e9f2;
}

.badge {
  position: absolute;
  top: -6px;
  right: -4px;
  background: var(--accent);
  color: white;
  border-radius: 999px;
  font-size: 10px;
  padding: 2px 6px;
}

.avatar {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  background: #ffb300;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  color: white;
}

.link-panel {
  background: white;
  border-radius: 20px;
  padding: 24px 28px;
  display: flex;
  justify-content: space-between;
  gap: 20px;
  box-shadow: 0 20px 45px rgba(15, 70, 170, 0.08);
}

.link-panel h2 {
  font-size: 20px;
  color: var(--text);
}

.link-panel p {
  color: #7b8ba5;
}

.report-hint {
  margin-top: 12px;
  font-size: 13px;
  color: #7b8ba5;
}

.report-link {
  color: var(--deep);
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 3px;

  &:hover {
    color: var(--accent-dark);
  }
}

.link-input {
  display: flex;
  gap: 12px;
  align-items: center;
}

.link-input input {
  width: 680px;
  border-radius: 14px;
  padding: 12px 16px;
  border: 2px solid #d8e0ef;
  background: #f8f9ff;
  transition: border-color 0.2s, box-shadow 0.2s, background 0.2s;

  &:focus {
    outline: none;
    border-color: var(--accent);
    background: white;
    box-shadow: 0 0 0 3px rgba(250, 169, 67, 0.2);
  }
}

.link-input button {
  border-radius: 14px;
  padding: 12px 18px;
  background: var(--accent);
  color: white;
  box-shadow: 0 15px 25px rgba(250, 169, 67, 0.25);
}

.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 20px;
}

.summary-card {
  background: white;
  border-radius: 20px;
  padding: 20px;
  box-shadow: 0 20px 45px rgba(13, 71, 161, 0.05);
}

.icon-wrapper {
  width: 42px;
  height: 42px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 12px;
  font-size: 22px;
  color: white;
}
.icon-wrapper.danger {
  background:rgb(255, 105, 36);
}
.icon-wrapper.accent {
  background: var(--accent);
}
.icon-wrapper.mint {
  background: #6bb89d;
}
.icon-wrapper.peach {
  background: #f4b19d;
}

.summary-card .value {
  font-size: 32px;
  font-weight: 700;
  color: var(--text);
}
.summary-card .label {
  color: #7b8ba5;
}

</style>
