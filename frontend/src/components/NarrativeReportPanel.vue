<template>
  <div class="narrative-panel">
    <div v-if="!bvid" class="narrative-empty">
      <p>请先完成视频分析并确保已解析出 BV 号。</p>
    </div>
    <template v-else>
      <div class="narrative-toolbar">
        <button type="button" class="btn-primary" :disabled="loading" @click="fetchReport">
          {{ loading ? '生成中…' : '刷新叙事报告' }}
        </button>
        <span class="toolbar-hint">固定 Jinja2 模板 + 统计数据填充</span>
        <div class="export-group">
          <span class="export-label">导出</span>
          <button type="button" class="btn-outline" :disabled="exporting || !ready" @click="doExport('pdf')">PDF</button>
          <button type="button" class="btn-outline" :disabled="exporting || !ready" @click="doExport('markdown')">
            Markdown
          </button>
          <button type="button" class="btn-outline" :disabled="exporting || !ready" @click="doExport('json')">JSON</button>
        </div>
      </div>
      <p v-if="error" class="narrative-error">{{ error }}</p>
      <div v-else-if="loading && !ready" class="narrative-loading">正在生成叙事报告…</div>
      <div v-else-if="ready" class="narrative-preview">
        <aside v-if="meta" class="meta-card">
          <h4>关键指标（meta）</h4>
          <ul>
            <li>风险等级：<strong>{{ meta.risk_level }}</strong></li>
            <li>综合得分：{{ meta.total_score }} / 10</li>
            <li>风险占比：{{ (meta.violation_ratio * 100).toFixed(2) }}%</li>
            <li>主导情感：{{ meta.dominant_sentiment }}</li>
          </ul>
        </aside>
        <div class="narrative-html" v-html="html"></div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, watch, computed } from 'vue'
import axios from 'axios'
import request from '@/utils/request'
import { useUserStore } from '@/stores/user'

const props = defineProps({
  bvid: { type: String, default: '' },
})

const loading = ref(false)
const exporting = ref(false)
const error = ref('')
const html = ref('')
const meta = ref(null)

const ready = computed(() => Boolean(props.bvid && html.value))

watch(
  () => props.bvid,
  (bv) => {
    html.value = ''
    meta.value = null
    error.value = ''
    if (bv) fetchReport()
  },
  { immediate: true }
)

async function fetchReport() {
  if (!props.bvid) return
  error.value = ''
  loading.value = true
  try {
    const data = await request.get(`get_narrative_bullet_report?bvid=${encodeURIComponent(props.bvid)}`)
    if (data?.error) {
      error.value = data.error
      html.value = ''
      meta.value = null
      return
    }
    html.value = data.html || ''
    meta.value = data.meta || null
  } catch (e) {
    error.value = e.response?.data?.error || e.message || '加载失败'
    html.value = ''
    meta.value = null
  } finally {
    loading.value = false
  }
}

function parseFilenameFromCd(cd) {
  if (!cd) return null
  const m = /filename\*=UTF-8''([^;]+)|filename="([^"]+)"|filename=([^;]+)/i.exec(cd)
  const raw = m ? (m[1] || m[2] || m[3] || '').trim() : ''
  try {
    return raw ? decodeURIComponent(raw.replace(/^"|"$/g, '')) : null
  } catch {
    return raw || null
  }
}

async function doExport(format) {
  if (!props.bvid || !ready.value) return
  exporting.value = true
  error.value = ''
  const base = (import.meta.env.VITE_APP_BASE_API || '').replace(/\/?$/, '/')
  const { accessToken } = useUserStore()
  try {
    const res = await axios.get(`${base}export_narrative_bullet_report`, {
      params: { bvid: props.bvid, format },
      responseType: 'blob',
      headers: accessToken ? { 'access-token': accessToken } : {},
    })
    const ct = res.headers['content-type'] || ''
    if (ct.includes('application/json')) {
      const text = await res.data.text()
      let msg = '导出失败'
      try {
        const j = JSON.parse(text)
        if (j.error) msg = j.error
      } catch {
        /* ignore */
      }
      throw new Error(msg)
    }
    const ext = { markdown: 'md', json: 'json', pdf: 'pdf' }[format] || 'txt'
    const fallback = `narrative_report_${props.bvid}.${ext}`
    const filename = parseFilenameFromCd(res.headers['content-disposition']) || fallback
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.rel = 'noopener'
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  } catch (e) {
    error.value = e.message || '导出失败'
  } finally {
    exporting.value = false
  }
}

defineExpose({ fetchReport })
</script>

<style lang="scss" scoped>
.narrative-panel {
  --deep: #425d5f;
  --accent: #faa943;
  --accent-dark: #f08b2a;
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-height: 280px;
}

.narrative-empty,
.narrative-loading {
  padding: 32px;
  text-align: center;
  color: #7b8ba5;
}

.narrative-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px 16px;
}

.toolbar-hint {
  font-size: 13px;
  color: #7b8ba5;
  flex: 1;
  min-width: 200px;
}

.export-group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.export-label {
  font-size: 13px;
  color: #556d6f;
  margin-right: 4px;
}

.btn-primary {
  padding: 10px 22px;
  border: none;
  border-radius: 10px;
  background: linear-gradient(135deg, var(--accent), var(--accent-dark));
  color: #fff;
  font-weight: 600;
  cursor: pointer;
  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
}

.btn-outline {
  padding: 8px 14px;
  border-radius: 8px;
  border: 1px solid rgba(66, 93, 95, 0.25);
  background: #fff;
  color: #425d5f;
  font-size: 13px;
  cursor: pointer;
  &:hover:not(:disabled) {
    border-color: var(--deep);
    color: var(--deep);
  }
  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
}

.narrative-error {
  margin: 0;
  padding: 12px 14px;
  border-radius: 10px;
  background: rgba(228, 93, 72, 0.1);
  color: #b03a2a;
  font-size: 14px;
}

.narrative-preview {
  display: grid;
  grid-template-columns: 220px 1fr;
  gap: 20px;
  align-items: start;
  @media (max-width: 900px) {
    grid-template-columns: 1fr;
  }
}

.meta-card {
  background: #fbfaf6;
  border: 1px solid rgba(66, 93, 95, 0.12);
  border-radius: 12px;
  padding: 14px 16px;
  font-size: 13px;
  color: #556d6f;
  h4 {
    margin: 0 0 10px;
    font-size: 14px;
    color: #2f3e47;
  }
  ul {
    margin: 0;
    padding-left: 18px;
    line-height: 1.6;
  }
  strong {
    color: #e45d48;
  }
}

.narrative-html {
  background: #fff;
  border: 1px solid rgba(66, 93, 95, 0.1);
  border-radius: 12px;
  padding: 22px 26px;
  font-size: 14px;
  color: #2f3e47;
  line-height: 1.65;
  max-height: calc(100vh - 280px);
  overflow-y: auto;
}

.narrative-html :deep(h1) {
  font-size: 1.35rem;
  margin: 0 0 12px;
  color: #294d61;
  border-bottom: 2px solid #faa943;
  padding-bottom: 8px;
}
.narrative-html :deep(h2) {
  font-size: 1.1rem;
  margin: 22px 0 10px;
  color: #425d5f;
}
.narrative-html :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0;
  font-size: 13px;
}
.narrative-html :deep(th),
.narrative-html :deep(td) {
  border: 1px solid #ddd;
  padding: 8px 10px;
  text-align: left;
}
.narrative-html :deep(th) {
  background: #eef4f4;
}
.narrative-html :deep(ul) {
  padding-left: 20px;
}
.narrative-html :deep(blockquote) {
  margin: 12px 0;
  padding: 10px 14px;
  background: rgba(250, 169, 67, 0.08);
  border-left: 4px solid #faa943;
  color: #556d6f;
}
</style>
