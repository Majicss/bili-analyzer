<template>
  <section class="records-section">
    <div class="section-header records-header">
      <div class="records-title-block">
        <h3>检测记录</h3>
        <p v-if="subtitle" class="records-sub">{{ subtitle }}</p>
      </div>
      <div class="records-actions">
        <button class="ghost-btn" type="button" @click="refreshRecords">刷新列表</button>
      </div>
    </div>
    <div class="table-wrapper" v-if="recordsLoading">
      <p class="table-state">正在加载检测记录...</p>
    </div>
    <div class="table-wrapper" v-else-if="detectionRecords.length">
      <table class="records-table">
        <thead>
          <tr>
            <th><span class="th-dot"></span>ID</th>
            <th><span class="th-dot"></span>视频名</th>
            <th><span class="th-dot"></span>BV号</th>
            <th><span class="th-dot"></span>数据大小</th>
            <th><span class="th-dot"></span>弹幕总数</th>
            <th><span class="th-dot"></span>评论总数</th>
            <th><span class="th-dot"></span>风险弹幕数</th>
            <th><span class="th-dot"></span>风险评论数</th>
            <th><span class="th-dot"></span>风险比例</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="record in detectionRecords" :key="record.id">
            <td class="id-cell">#{{ record.id }}</td>
            <td class="video-name" :title="record.video_name">{{ record.video_name }}</td>
            <td class="bvid-cell">{{ record.bvid }}</td>
            <td>
              <span class="data-size-pill">{{ formatDataSize(record.data_size) }}</span>
            </td>
            <td>{{ record.total_danmaku?.toLocaleString() || 0 }}</td>
            <td>{{ record.total_comments?.toLocaleString() || 0 }}</td>
            <td class="danger-text">{{ record.violence_danmaku?.toLocaleString() || 0 }}</td>
            <td class="danger-text">{{ record.violence_comments?.toLocaleString() || 0 }}</td>
            <td class="ratio-cell">{{ record.risk_ratio }}%</td>
          </tr>
        </tbody>
      </table>
      <div class="records-footer">
        <div class="pagination-info">
          共 <span class="number">{{ pagination.total.toLocaleString() }}</span> 条记录， 当前第
          <span class="number">{{ pagination.page }}</span> / {{ totalPages }} 页
        </div>
        <div class="pagination-controls">
          <button class="ghost-btn pagination-btn" :disabled="pagination.page === 1" @click="toPrev">上一页</button>
          <div class="page-indicator">
            <span class="current">{{ pagination.page }}</span>
            <span class="divider">/</span>
            <span>{{ totalPages }}</span>
          </div>
          <button
            class="ghost-btn pagination-btn"
            :disabled="pagination.page === totalPages"
            @click="toNext"
          >
            下一页
          </button>
        </div>
      </div>
    </div>
    <div class="table-wrapper" v-else>
      <p class="table-state empty">暂无检测记录，去「视频分析」分析一个视频试试吧。</p>
    </div>
  </section>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import request from "@/utils/request";

defineProps({
  subtitle: {
    type: String,
    default: "",
  },
});

const detectionRecords = ref([]);
const recordsLoading = ref(false);
const pagination = reactive({
  page: 1,
  pageSize: 8,
  total: 0,
});

const totalPages = computed(() => {
  return pagination.pageSize
    ? Math.max(1, Math.ceil(pagination.total / pagination.pageSize))
    : 1;
});

const formatDataSize = (size) => {
  if (size === null || size === undefined) return "0 B";
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1024 / 1024).toFixed(2)} MB`;
};

const fetchDetectionRecords = async () => {
  try {
    recordsLoading.value = true;
    const response = await request.get("get_detection_records", {
      params: {
        page: pagination.page,
        page_size: pagination.pageSize,
      },
    });
    const payload = response.Data || response || {};
    const records = payload.records || [];
    const meta = payload.pagination || {};
    detectionRecords.value = Array.isArray(records) ? records : [];
    if (typeof meta.total === "number") pagination.total = meta.total;
    if (typeof meta.page === "number") pagination.page = meta.page || 1;
    if (typeof meta.page_size === "number") pagination.pageSize = meta.page_size || pagination.pageSize;
  } catch (error) {
    console.error("获取检测记录时出错:", error);
    detectionRecords.value = [];
  } finally {
    recordsLoading.value = false;
  }
};

const refreshRecords = () => {
  fetchDetectionRecords();
};

const goToPage = (target) => {
  const pages = totalPages.value;
  if (target < 1 || target > pages || target === pagination.page) return;
  pagination.page = target;
  fetchDetectionRecords();
};

const toPrev = () => goToPage(pagination.page - 1);
const toNext = () => goToPage(pagination.page + 1);

const resetPaginationAndFetch = () => {
  pagination.page = 1;
  fetchDetectionRecords();
};

defineExpose({
  refreshRecords,
  resetPaginationAndFetch,
});
</script>

<style lang="scss" scoped>
.records-section {
  --deep: #425d5f;
  --text: #2f3e47;
  --accent: #faa943;
  --accent-dark: #f08b2a;
  width: 100%;
  box-sizing: border-box;
  background: white;
  border-radius: 20px;
  padding: 24px;
  box-shadow: 0 20px 45px rgba(13, 71, 161, 0.05);
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 12px;
}

.records-title-block {
  flex: 1;
  min-width: 0;
}

.records-header h3 {
  margin: 0 0 6px;
  font-size: 18px;
  color: var(--text);
}

.records-sub {
  margin: 0;
  font-size: 13px;
  color: #7b8ba5;
  line-height: 1.5;
}

.records-actions {
  flex-shrink: 0;
}

.ghost-btn {
  border-radius: 12px;
  padding: 8px 16px;
  border: 1px solid #dbe3f3;
  color: var(--text);
  background: #fff;
  cursor: pointer;
}

.records-actions .ghost-btn {
  border-color: #bacacb;
}

.table-wrapper {
  border: 1px solid #dbe3f3;
  border-radius: 18px;
  overflow-x: auto;
  background: #fdfdfb;
  box-shadow: inset 0 0 0 1px rgba(250, 169, 67, 0.05);
  position: relative;
}

.records-table {
  width: 100%;
  min-width: 960px;
  border-collapse: collapse;
}

.records-table thead {
  background: #5f6f74;
}

.records-table th {
  text-align: left;
  padding: 14px 18px;
  font-size: 14px;
  color: #ffffff;
  letter-spacing: 0.5px;
  text-transform: uppercase;
}

.th-dot {
  display: inline-flex;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  margin-right: 8px;
  background: linear-gradient(135deg, var(--accent), #ff8a00);
  box-shadow: 0 0 6px rgba(250, 169, 67, 0.6);
}

.records-table td {
  padding: 14px 18px;
  border-top: 1px solid #edf2f4;
  font-size: 14px;
  color: var(--text);
}

.records-table tbody tr:hover {
  background: rgba(66, 93, 95, 0.08);
}

.id-cell {
  color: var(--accent);
  font-weight: 600;
}

.video-name {
  max-width: 260px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bvid-cell {
  font-family: "JetBrains Mono", "Courier New", monospace;
  font-size: 13px;
  color: #567579;
}

.data-size-pill {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgb(249, 240, 215);
  color: var(--accent-dark);
  font-weight: 600;
  font-size: 13px;
}

.danger-text {
  font-weight: 600;
}

.ratio-cell {
  color: var(--accent-dark) !important;
  font-weight: 700;
}

.table-state {
  text-align: center;
  padding: 40px 0;
  color: #7b8ba5;
  font-size: 15px;
}

.table-state.empty {
  color: #9aa7b1;
}

.records-footer {
  padding: 18px 22px;
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
  justify-content: space-between;
  border-top: 1px solid rgba(186, 202, 203, 0.5);
  background: linear-gradient(120deg, #fff, rgba(250, 169, 67, 0.06));
}

.pagination-info {
  color: #6a7c84;
  font-size: 14px;
}

.pagination-info .number {
  color: var(--accent);
  font-weight: 700;
  margin: 0 4px;
}

.pagination-controls {
  display: flex;
  align-items: center;
  gap: 12px;
}

.pagination-btn {
  border-color: rgba(250, 169, 67, 0.6);
  color: var(--accent);
  transition: background 0.2s, color 0.2s, border-color 0.2s;
}

.pagination-btn:hover:not(:disabled) {
  background: rgba(250, 169, 67, 0.14);
  border-color: var(--accent);
}

.pagination-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.page-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  color: var(--deep);
}

.page-indicator .current {
  color: #ff8a00;
  font-size: 18px;
}

.page-indicator .divider {
  color: #c0c7c9;
}
</style>
