<template>
  <div class="combined-panel">
    <div v-if="!bvid" class="combined-empty">
      <p>请先完成视频分析并确保已解析出 BV 号。</p>
    </div>
    <template v-else>
      <div class="combined-toolbar">
        <button type="button" class="btn-primary" :disabled="loading" @click="fetchReport">
          {{ loading ? '生成中…' : '刷新综合报告' }}
        </button>
        <span class="toolbar-hint">叙事模板 + 弹幕评论聚合，整合在同一份报告中</span>
        <div class="export-group">
          <span class="export-label">导出</span>
          <button type="button" class="btn-outline" :disabled="exporting || !ready" @click="doExport('pdf')">PDF</button>
          <button type="button" class="btn-outline" :disabled="exporting || !ready" @click="doExport('markdown')">
            Markdown
          </button>
          <button type="button" class="btn-outline" :disabled="exporting || !ready" @click="doExport('json')">JSON</button>
        </div>
      </div>
      <p v-if="error" class="combined-error">{{ error }}</p>
      <div v-else-if="loading && !ready" class="combined-loading">正在生成综合报告…</div>
      <div v-else-if="ready" class="combined-body">
        <header class="combined-hero">
          <h2 class="combined-title">
            <iconify icon="mdi:file-chart-outline" />
            {{ heroTitle }}
          </h2>
          <p class="combined-meta">
            BV：{{ data.bvid }} · 生成时间：{{ data.report?.generated_at }}
          </p>
        </header>

        <section v-if="meta" class="metric-strip">
          <article class="metric-card metric-card--danger">
            <span class="metric-label">风险等级</span>
            <strong>{{ meta.risk_level }}</strong>
          </article>
          <article class="metric-card metric-card--accent">
            <span class="metric-label">综合得分</span>
            <strong>{{ meta.total_score }} / 10</strong>
          </article>
          <article class="metric-card">
            <span class="metric-label">风险占比</span>
            <strong>{{ ratioPct }}%</strong>
          </article>
          <article class="metric-card metric-card--soft">
            <span class="metric-label">主导情感</span>
            <strong>{{ meta.dominant_sentiment }}</strong>
          </article>
        </section>

        <section class="report-section">
          <h3 class="section-title">
            <span class="section-tag">一</span>
            叙事分析
          </h3>
          <div class="narrative-html" v-html="data.narrative?.html"></div>
        </section>

        <section v-if="data.report?.insights?.length" class="report-section">
          <h3 class="section-title">
            <span class="section-tag">二</span>
            结论摘要
          </h3>
          <ul class="insight-list">
            <li v-for="(t, idx) in data.report.insights" :key="idx">{{ t }}</li>
          </ul>
        </section>

        <div class="report-grid-two">
          <section class="report-section">
            <h3 class="section-title">弹幕概览</h3>
            <ul class="kv">
              <li><span>条数</span><strong>{{ d.count ?? 0 }}</strong></li>
              <li>
                <span>近似独立发送者</span><strong>{{ d.unique_sender_hash_count ?? 0 }}</strong>
              </li>
              <li v-if="d.sentiment">
                <span>情感（抽样）</span>
                <strong>正 {{ d.sentiment.positive }} · 负 {{ d.sentiment.negative }}</strong>
              </li>
            </ul>
            <h4 class="sub">关键词 Top</h4>
            <div class="tags">
              <span v-for="kw in (d.top_keywords || []).slice(0, 15)" :key="'dm-' + kw.word" class="tag">{{ kw.word }}</span>
              <span v-if="!(d.top_keywords || []).length" class="muted">暂无</span>
            </div>
            <h4 class="sub">时间轴分段</h4>
            <div class="segment-table">
              <div v-for="seg in (d.time_segments || []).slice(0, 12)" :key="seg.segment" class="seg-row">
                <span>{{ seg.segment }}</span><span>{{ seg.count }} 条</span>
              </div>
            </div>
          </section>

          <section class="report-section">
            <h3 class="section-title">评论概览</h3>
            <ul class="kv">
              <li><span>本次抓取</span><strong>{{ c.fetched_count ?? 0 }} 条</strong></li>
              <li><span>平台评论总数</span><strong>{{ c.platform_total ?? '—' }}</strong></li>
              <li><span>平均点赞</span><strong>{{ c.avg_like ?? 0 }}</strong></li>
              <li v-if="c.sentiment">
                <span>情感（抽样）</span>
                <strong>正 {{ c.sentiment.positive }} · 负 {{ c.sentiment.negative }}</strong>
              </li>
            </ul>
            <h4 class="sub">关键词 Top</h4>
            <div class="tags">
              <span v-for="kw in (c.top_keywords || []).slice(0, 15)" :key="'c-' + kw.word" class="tag tag-alt">{{ kw.word }}</span>
              <span v-if="!(c.top_keywords || []).length" class="muted">暂无</span>
            </div>
            <h4 class="sub">高赞评论摘录</h4>
            <ul class="top-comments">
              <li v-for="(row, idx) in (c.top_by_like || []).slice(0, 6)" :key="idx">
                <span class="like">{{ row.like }} 赞</span>
                {{ row.content }}
              </li>
            </ul>
          </section>
        </div>

        <section class="report-section">
          <h3 class="section-title">语言暴力 / 风险概览</h3>
          <ul class="kv kv-inline">
            <li><span>弹幕</span><strong>{{ vo.danmaku_violence ?? 0 }} / {{ vo.danmaku_total ?? 0 }}</strong></li>
            <li><span>评论</span><strong>{{ vo.comments_violence ?? 0 }} / {{ vo.comments_total ?? 0 }}</strong></li>
            <li><span>合计风险占比</span><strong>{{ vo.risk_percent ?? 0 }}%</strong></li>
          </ul>
          <p class="hint">
            若数值均为 0，可能尚未在「语言暴力检测」中加载模型标注；可先切换该维度完成检测后再刷新本报告。
          </p>
        </section>

        <section v-if="data.report?.risk_content_samples?.length" class="report-section">
          <h3 class="section-title">风险文本样例</h3>
          <ul class="samples">
            <li v-for="(s, idx) in data.report.risk_content_samples" :key="idx">
              <span class="src">{{ s.source === 'danmaku' ? '弹幕' : '评论' }}</span>
              {{ s.content }}
            </li>
          </ul>
        </section>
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
const data = ref(null)

const ready = computed(() => Boolean(props.bvid && data.value))
const meta = computed(() => data.value?.narrative?.meta || null)
const d = computed(() => data.value?.report?.danmaku || {})
const c = computed(() => data.value?.report?.comments || {})
const vo = computed(() => data.value?.report?.violence_overview || {})
const heroTitle = computed(() => {
  const t = data.value?.report?.video?.title || meta.value?.video_title
  return t ? `${t} · 综合分析报告` : '弹幕与评论综合分析报告'
})
const ratioPct = computed(() => {
  const r = Number(meta.value?.violation_ratio || 0)
  return (r * 100).toFixed(2)
})

watch(
  () => props.bvid,
  (bv) => {
    data.value = null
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
    const res = await request.get(`get_combined_report?bvid=${encodeURIComponent(props.bvid)}`)
    if (res?.error) {
      error.value = res.error
      data.value = null
      return
    }
    data.value = res
  } catch (e) {
    error.value = e.response?.data?.error || e.message || '加载失败'
    data.value = null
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
    const res = await axios.get(`${base}export_combined_report`, {
      params: { bvid: props.bvid, format },
      responseType: 'blob',
      headers: accessToken ? { 'access-token': accessToken } : {},
    })
    const ct = res.headers['content-type'] || ''
    if (ct.includes('application/json') && format !== 'json') {
      const text = await res.data.text()
      let msg = '导出失败'
      try {
        const j = JSON.parse(text)
        if (j.error) msg = j.error
      } catch { /* ignore */ }
      throw new Error(msg)
    }
    const ext = { markdown: 'md', json: 'json', pdf: 'pdf' }[format] || 'txt'
    const fallback = `combined_report_${props.bvid}.${ext}`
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
.combined-panel {
  --deep: #425d5f;
  --accent: #faa943;
  --accent-dark: #f08b2a;
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-height: 280px;
}

.combined-empty,
.combined-loading {
  padding: 32px;
  text-align: center;
  color: #7b8ba5;
  font-size: 15px;
}

.combined-toolbar {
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
  &:disabled { opacity: 0.6; cursor: not-allowed; }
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
  &:disabled { opacity: 0.5; cursor: not-allowed; }
}

.combined-error {
  margin: 0;
  padding: 12px 14px;
  border-radius: 10px;
  background: rgba(228, 93, 72, 0.1);
  color: #b03a2a;
  font-size: 14px;
}

.combined-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.combined-hero { margin: 0; }

.combined-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 700;
  color: #2f3e47;
}

.combined-meta {
  margin: 0;
  font-size: 13px;
  color: #7b8ba5;
  line-height: 1.5;
}

.metric-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  @media (max-width: 900px) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.metric-card {
  background: #fbfaf6;
  border: 1px solid rgba(66, 93, 95, 0.1);
  border-radius: 12px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  position: relative;
  overflow: hidden;

  &::before {
    content: "";
    position: absolute;
    left: 0; top: 12px; bottom: 12px;
    width: 3px;
    border-radius: 0 3px 3px 0;
    background: var(--deep);
  }

  &.metric-card--accent::before { background: var(--accent); }
  &.metric-card--danger::before { background: #e45d48; }
  &.metric-card--soft::before { background: #6bb89d; }

  .metric-label {
    font-size: 12px;
    color: #7b8ba5;
  }
  strong {
    font-size: 20px;
    color: #263b3e;
    line-height: 1.1;
  }
}

.report-section {
  background: #fbfaf6;
  border: 1px solid rgba(66, 93, 95, 0.1);
  border-radius: 12px;
  padding: 18px 20px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 12px;
  font-size: 16px;
  color: #2f3e47;
}

.section-tag {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: linear-gradient(135deg, var(--accent), var(--accent-dark));
  color: #fff;
  font-weight: 700;
  font-size: 13px;
}

.insight-list {
  margin: 0;
  padding-left: 20px;
  color: #425d5f;
  font-size: 14px;
  line-height: 1.65;
}

.report-grid-two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: stretch;
  @media (max-width: 900px) {
    grid-template-columns: 1fr;
  }
}

/* 让两栏卡片高度一致；卡片底部最后一块（分段表 / 高赞列表）撑满剩余高度并自身滚动 */
.report-grid-two > .report-section {
  display: flex;
  flex-direction: column;
  min-height: 360px;
}

.report-grid-two > .report-section > .segment-table,
.report-grid-two > .report-section > .top-comments {
  flex: 1 1 auto;
  min-height: 0;
  max-height: none;
  overflow-y: auto;
}

h4.sub {
  margin: 16px 0 8px;
  font-size: 13px;
  color: #556d6f;
  font-weight: 600;
}

.kv {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;

  li {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    font-size: 13px;
    color: #6d7f82;
    span { flex-shrink: 0; }
    strong { color: #263b3e; font-size: 14px; text-align: right; }
  }
}

.kv-inline {
  flex-direction: row;
  flex-wrap: wrap;
  gap: 20px;
  li {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tag {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  background: rgba(66, 93, 95, 0.1);
  color: #425d5f;
}

.tag-alt {
  background: rgba(250, 169, 67, 0.15);
  color: #8a5a12;
}

.muted {
  font-size: 13px;
  color: #9aa8b5;
}

.segment-table {
  display: flex;
  flex-direction: column;
  gap: 6px;
  overflow-y: auto;
}

.seg-row {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #556d6f;
  padding: 4px 0;
  border-bottom: 1px dashed rgba(66, 93, 95, 0.12);
}

.top-comments {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 10px;

  li {
    font-size: 13px;
    color: #425d5f;
    line-height: 1.5;
    padding: 10px 12px;
    background: #fff;
    border-radius: 8px;
    border: 1px solid rgba(66, 93, 95, 0.08);
  }

  .like {
    display: inline-block;
    margin-right: 8px;
    font-weight: 600;
    color: var(--accent-dark);
  }
}

.hint {
  margin: 12px 0 0;
  font-size: 12px;
  color: #7b8ba5;
  line-height: 1.5;
}

.samples {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 8px;

  li {
    font-size: 13px;
    color: #556d6f;
    padding: 8px 10px;
    background: #fff;
    border-radius: 8px;
    border-left: 3px solid #e45d48;
    word-break: break-word;
  }

  .src {
    display: inline-block;
    margin-right: 8px;
    font-size: 11px;
    font-weight: 700;
    color: #e45d48;
  }
}

.narrative-html {
  background: #fff;
  border: 1px solid rgba(66, 93, 95, 0.08);
  border-radius: 10px;
  padding: 18px 22px;
  font-size: 14px;
  color: #2f3e47;
  line-height: 1.65;
}

.narrative-html :deep(h1) {
  font-size: 1.25rem;
  margin: 0 0 12px;
  color: #294d61;
  border-bottom: 2px solid #faa943;
  padding-bottom: 8px;
}
.narrative-html :deep(h2) {
  font-size: 1.05rem;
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
.narrative-html :deep(th) { background: #eef4f4; }
.narrative-html :deep(ul) { padding-left: 20px; }
.narrative-html :deep(blockquote) {
  margin: 12px 0;
  padding: 10px 14px;
  background: rgba(250, 169, 67, 0.08);
  border-left: 4px solid #faa943;
  color: #556d6f;
}
</style>
