<template>
  <div class="report-page">
    <section class="toolbar">
      <div class="intro">
        <h1>数据聚合报告</h1>
        <p>聚合弹幕/评论量、关键词、时间分布、情感倾向、语言暴力概览与高赞评论；支持导出 PDF（含条形示意）、Markdown、JSON。</p>
        <p class="subnav">
          <router-link to="/reports">← 报告模式选择</router-link>
          <span class="sep">|</span>
          <router-link to="/report-template">模板叙事报告</router-link>
        </p>
      </div>
      <div class="link-row">
        <input
          v-model="link"
          type="text"
          class="link-input"
          placeholder="粘贴视频链接或 BV 号，例如 https://www.bilibili.com/video/BV1ua411p7iA/"
        />
        <button type="button" class="btn-go" :disabled="loading" @click="run">
          {{ loading ? '拉取中…' : '生成报告' }}
        </button>
      </div>
      <p v-if="parseError" class="field-error">{{ parseError }}</p>
    </section>
    <BulletCommentReportPanel v-if="bvid" :key="bvid" :bvid="bvid" />
    <p v-else class="placeholder">输入链接后点击「生成报告」。若数据库尚无缓存，系统将自动抓取弹幕与评论。</p>

    <div class="records-wrap">
      <DetectionRecordsPanel
        ref="recordsPanelRef"
        subtitle="已在系统中分析过、数据库有缓存的视频如下，可复制 BV 号到上方输入框。"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import request from '@/utils/request'
import BulletCommentReportPanel from '@/components/BulletCommentReportPanel.vue'
import DetectionRecordsPanel from '@/components/DetectionRecordsPanel.vue'

const recordsPanelRef = ref(null)

const link = ref(localStorage.getItem('link') || '')
const bvid = ref('')
const loading = ref(false)
const parseError = ref('')

function extractBvid(input) {
  const s = (input || '').trim()
  const m = s.match(/https:\/\/www\.bilibili\.com\/video\/([a-zA-Z0-9]+)/)
  if (m) return m[1]
  const m2 = s.match(/\b(BV[a-zA-Z0-9]{8,})\b/i)
  if (m2) return m2[1]
  return ''
}

async function run() {
  parseError.value = ''
  const bv = extractBvid(link.value)
  if (!bv) {
    parseError.value = '请输入有效的 B 站视频链接或 BV 号'
    return
  }
  loading.value = true
  bvid.value = ''
  try {
    localStorage.setItem('link', link.value)
    await request.get(`get_video_danmaku?bvid=${encodeURIComponent(bv)}`)
    bvid.value = bv
  } catch (e) {
    parseError.value = e.response?.data?.error || e.message || '拉取视频数据失败'
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await nextTick()
  recordsPanelRef.value?.resetPaginationAndFetch?.()
})
</script>

<style lang="scss" scoped>
.report-page {
  --deep: #425d5f;
  --accent: #faa943;
  --accent-dark: #f08b2a;
  --bg: #f7f6f1;
  min-height: calc(100vh - 80px);
  padding: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.45), rgba(247, 246, 241, 0)), var(--bg);
}

.toolbar {
  background: #fff;
  border-radius: 14px;
  padding: 20px 24px;
  margin-bottom: 20px;
  border: 1px solid rgba(66, 93, 95, 0.08);
  box-shadow: 0 12px 30px rgba(66, 93, 95, 0.08);
}

.intro h1 {
  margin: 0 0 8px;
  font-size: 22px;
  color: #2f3e47;
}

.intro p {
  margin: 0 0 10px;
  font-size: 14px;
  color: #6d7f82;
  line-height: 1.55;
}

.subnav {
  font-size: 13px;
  margin-bottom: 8px !important;
  a {
    color: #425d5f;
    font-weight: 600;
    text-decoration: none;
    &:hover {
      color: #f08b2a;
      text-decoration: underline;
    }
  }
  .sep {
    margin: 0 8px;
    color: #bacacb;
  }
}

.link-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  align-items: center;
}

.link-input {
  flex: 1;
  min-width: 240px;
  padding: 12px 18px;
  border: 2px solid rgba(186, 202, 203, 0.35);
  border-radius: 12px;
  font-size: 14px;
  &:focus {
    outline: none;
    border-color: var(--accent);
  }
}

.btn-go {
  padding: 12px 24px;
  border: none;
  border-radius: 12px;
  font-weight: 600;
  color: #fff;
  cursor: pointer;
  background: linear-gradient(135deg, var(--accent), var(--accent-dark));
  &:disabled {
    opacity: 0.65;
    cursor: not-allowed;
  }
}

.field-error {
  margin: 10px 0 0;
  color: #c0392b;
  font-size: 14px;
}

.placeholder {
  padding: 40px 20px;
  text-align: center;
  color: #7b8ba5;
  font-size: 15px;
}

/* 与上方 .toolbar 同宽：占满 .report-page 内容区（toolbar 无 max-width） */
.records-wrap {
  margin-top: 28px;
  width: 100%;
  box-sizing: border-box;
}
</style>
