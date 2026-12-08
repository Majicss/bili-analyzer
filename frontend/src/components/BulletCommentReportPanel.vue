<template>
  <div class="report-panel">
    <div v-if="!bvid" class="report-empty">
      <p>请先完成视频分析并确保已解析出 BV 号。</p>
    </div>
    <template v-else>
      <div class="report-toolbar">
        <button type="button" class="btn-primary" :disabled="loading" @click="fetchReport">
          {{ loading ? '生成中…' : '刷新报告' }}
        </button>
        <span class="toolbar-hint">基于当前已缓存的弹幕与评论数据聚合；PDF 为服务端排版（含时间分布条形示意）</span>
        <div class="export-group">
          <span class="export-label">导出</span>
          <button type="button" class="btn-outline" :disabled="exporting || !report" @click="doExport('pdf')">PDF</button>
          <button type="button" class="btn-outline" :disabled="exporting || !report" @click="doExport('markdown')">
            Markdown
          </button>
          <button type="button" class="btn-outline" :disabled="exporting || !report" @click="doExport('json')">JSON</button>
        </div>
      </div>
      <p v-if="error" class="report-error">{{ error }}</p>
      <div v-else-if="loading && !report" class="report-loading">正在生成分析报告…</div>
      <div v-else-if="report" class="report-body">
        <header class="report-hero">
          <h2 class="report-title">
            <iconify icon="mdi:file-chart-outline" />
            弹幕与评论分析报告
          </h2>
          <p class="report-meta">
            {{ report.video?.title || '—' }} · {{ report.bvid }} · 生成于 {{ report.generated_at }}
          </p>
        </header>

        <section v-if="report.insights?.length" class="report-card insights">
          <h3>结论摘要</h3>
          <ul>
            <li v-for="(t, idx) in report.insights" :key="idx">{{ t }}</li>
          </ul>
        </section>

        <div class="report-grid-two">
          <section class="report-card">
            <h3>弹幕概览</h3>
            <ul class="kv">
              <li><span>条数</span><strong>{{ report.danmaku?.count ?? 0 }}</strong></li>
              <li>
                <span>发送端哈希（近似独立发送者）</span><strong>{{ report.danmaku?.unique_sender_hash_count ?? 0 }}</strong>
              </li>
              <li v-if="report.danmaku?.sentiment">
                <span>情感倾向（抽样）</span>
                <strong>正向 {{ report.danmaku.sentiment.positive }} · 负向 {{ report.danmaku.sentiment.negative }}</strong>
              </li>
            </ul>
            <h4 class="sub">关键词 Top</h4>
            <div class="tags">
              <span v-for="kw in (report.danmaku?.top_keywords || []).slice(0, 15)" :key="'dm-' + kw.word" class="tag">{{
                kw.word
              }}</span>
              <span v-if="!(report.danmaku?.top_keywords || []).length" class="muted">暂无</span>
            </div>
            <h4 class="sub">时间轴分段</h4>
            <div class="segment-table">
              <div v-for="seg in (report.danmaku?.time_segments || []).slice(0, 12)" :key="seg.segment" class="seg-row">
                <span>{{ seg.segment }}</span><span>{{ seg.count }} 条</span>
              </div>
            </div>
          </section>

          <section class="report-card">
            <h3>评论概览</h3>
            <ul class="kv">
              <li><span>本次抓取</span><strong>{{ report.comments?.fetched_count ?? 0 }} 条</strong></li>
              <li><span>平台评论总数</span><strong>{{ report.comments?.platform_total ?? '—' }}</strong></li>
              <li><span>平均点赞</span><strong>{{ report.comments?.avg_like ?? 0 }}</strong></li>
              <li v-if="report.comments?.sentiment">
                <span>情感倾向（抽样）</span>
                <strong>正向 {{ report.comments.sentiment.positive }} · 负向 {{ report.comments.sentiment.negative }}</strong>
              </li>
            </ul>
            <h4 class="sub">关键词 Top</h4>
            <div class="tags">
              <span v-for="kw in (report.comments?.top_keywords || []).slice(0, 15)" :key="'c-' + kw.word" class="tag tag-alt">{{
                kw.word
              }}</span>
              <span v-if="!(report.comments?.top_keywords || []).length" class="muted">暂无</span>
            </div>
            <h4 class="sub">高赞评论摘录</h4>
            <ul class="top-comments">
              <li v-for="(row, idx) in (report.comments?.top_by_like || []).slice(0, 6)" :key="idx">
                <span class="like">{{ row.like }} 赞</span>
                {{ row.content }}
              </li>
            </ul>
          </section>
        </div>

        <section class="report-card">
          <h3>语言暴力 / 风险概览</h3>
          <ul class="kv kv-inline">
            <li>
              <span>弹幕</span><strong>{{ vo.danmaku_violence ?? 0 }} / {{ vo.danmaku_total ?? 0 }}</strong>
            </li>
            <li>
              <span>评论</span><strong>{{ vo.comments_violence ?? 0 }} / {{ vo.comments_total ?? 0 }}</strong>
            </li>
            <li>
              <span>合计风险占比</span><strong>{{ vo.risk_percent ?? 0 }}%</strong>
            </li>
          </ul>
          <p class="hint">
            若数值均为 0，可能尚未在「语言暴力检测」中加载模型标注；可先切换该维度完成检测后再刷新本报告。
          </p>
        </section>

        <section v-if="report.risk_content_samples?.length" class="report-card">
          <h3>风险文本样例</h3>
          <ul class="samples">
            <li v-for="(s, idx) in report.risk_content_samples" :key="idx">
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
const report = ref(null)

const vo = computed(() => report.value?.violence_overview || {})

watch(
  () => props.bvid,
  (bv) => {
    report.value = null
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
    const data = await request.get(`get_bullet_comment_report?bvid=${encodeURIComponent(props.bvid)}`)
    if (data?.error) {
      error.value = data.error
      report.value = null
      return
    }
    report.value = data
  } catch (e) {
    const msg = e.response?.data?.error || e.message || '加载失败'
    error.value = msg
    report.value = null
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
  if (!props.bvid || !report.value) return
  exporting.value = true
  error.value = ''
  const base = (import.meta.env.VITE_APP_BASE_API || '').replace(/\/?$/, '/')
  const { accessToken } = useUserStore()
  try {
    const res = await axios.get(`${base}export_bullet_comment_report`, {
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
    const fallback = `bullet_comment_report_${props.bvid}.${ext}`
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
.report-panel {
  --deep: #425d5f;
  --accent: #faa943;
  --accent-dark: #f08b2a;
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-height: 280px;
}

.report-empty,
.report-loading {
  padding: 32px;
  text-align: center;
  color: #7b8ba5;
  font-size: 15px;
}

.report-toolbar {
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

.report-error {
  margin: 0;
  padding: 12px 14px;
  border-radius: 10px;
  background: rgba(228, 93, 72, 0.1);
  color: #b03a2a;
  font-size: 14px;
}

.report-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.report-hero {
  margin: 0;
}

.report-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 700;
  color: #2f3e47;
}

.report-meta {
  margin: 0;
  font-size: 13px;
  color: #7b8ba5;
  line-height: 1.5;
}

.report-card {
  background: #fbfaf6;
  border: 1px solid rgba(66, 93, 95, 0.1);
  border-radius: 12px;
  padding: 18px 20px;

  h3 {
    margin: 0 0 12px;
    font-size: 16px;
    color: #2f3e47;
  }

  h4.sub {
    margin: 16px 0 8px;
    font-size: 13px;
    color: #556d6f;
    font-weight: 600;
  }
}

.report-card.insights {
  background: linear-gradient(135deg, rgba(250, 169, 67, 0.08), rgba(66, 93, 95, 0.06));

  ul {
    margin: 0;
    padding-left: 20px;
    color: #425d5f;
    font-size: 14px;
    line-height: 1.65;
  }
}

.report-grid-two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  @media (max-width: 900px) {
    grid-template-columns: 1fr;
  }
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
    span {
      flex-shrink: 0;
    }
    strong {
      color: #263b3e;
      font-size: 14px;
      text-align: right;
    }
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
  max-height: 200px;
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
  }

  .src {
    display: inline-block;
    margin-right: 8px;
    font-size: 11px;
    font-weight: 700;
    color: #e45d48;
    text-transform: uppercase;
  }
}
</style>
