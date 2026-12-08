<template>
    <div v-cloak class="analyse-page">
        <div class="page-layout">
            <div class="dimension-sidebar">
                <button 
                    v-for="(t, idx) in tabs" 
                    :key="t" 
                    class="dimension-item"
                    @click="handleDimensionChange(idx)" 
                    :class="{ active: idx === index }"
                >
                    <iconify :icon="getTabIcon(t)" class="dimension-icon" />
                    <span class="dimension-text">{{ getTabLabel(t) }}</span>
                </button>
            </div>
            <div class="content-area" v-loading="loading">
                <div class="search-bar">
                    <input 
                        type="text" 
                        v-model="link" 
                        class="link-input"
                        placeholder="请粘贴B站视频链接，例如: https://www.bilibili.com/video/BV1ua411p7iA/" 
                    />
                    <button class="analyse-btn" @click="doAnalyse">开始分析</button>
                    <div class="source-switcher" v-if="i.bvid">
                        <button
                            type="button"
                            :class="['source-option', sourceType === 'danmaku' ? 'active' : '']"
                            @click="setSource('danmaku')"
                        >
                            <iconify icon="mdi:message-processing-outline" />
                            <span>弹幕</span>
                        </button>
                        <button
                            type="button"
                            :class="['source-option', sourceType === 'comments' ? 'active' : '']"
                            @click="setSource('comments')"
                        >
                            <iconify icon="mdi:comment-text-multiple-outline" />
                            <span>评论</span>
                        </button>
                    </div>
                </div>
                <div v-if="i.bvid && index === 5" class="insight-strip">
                    <article
                        v-for="card in sourceCards"
                        :key="card.label"
                        :class="['insight-card', card.tone]"
                    >
                        <div class="insight-icon">
                            <iconify :icon="card.icon" />
                        </div>
                        <div>
                            <p>{{ card.label }}</p>
                            <strong>{{ card.value }}</strong>
                        </div>
                    </article>
                </div>
                <div class="main-content">
                    <div v-if="index === 0" class="chart-container chart-container--video">
                        <div class="video-hero">
                            <div>
                                <h1 class="video-title">{{ i.title || i.part }}</h1>
                                <p class="video-duration">
                                    {{ i.owner?.name || 'Bilibili' }} · {{ i.bvid }} · {{ formateDuration(i.duration) }}
                                </p>
                            </div>
                        </div>
                        <div class="video-wrapper">
                            <iframe :src="`https://player.bilibili.com/player.html?bvid=${i.bvid}&page=1`" scrolling="no" border="0"
                                frameborder="no" framespacing="0" allowfullscreen="true" class="video-player"> </iframe>
                        </div>
                    </div>
                    <vue-echarts :api="lineApi" v-else-if="index === 1" class="chart-container" />
                    <vue-echarts :api="wordcloudApi" v-else-if="index === 2" class="chart-container" />
                    <vue-echarts :api="userBarApi" v-else-if="index === 3" class="chart-container" />
                    <vue-echarts :api="pieApi" v-else-if="index === 4" class="chart-container" />
                    <div v-else-if="index === 5" class="chart-container">
                        <div v-if="!currentViolenceLoaded" class="loading-state">
                            <p class="loading-text">正在加载{{ sourceLabel }}暴力检测数据...</p>
                            <div class="spinner"></div>
                        </div>
                        <vue-echarts v-else-if="i.bvid" :api="violencePieApi" class="chart-full" />
                    </div>
                    <div v-else-if="index === 6" class="chart-container report-tab">
                        <CombinedReportPanel v-if="i.bvid" :bvid="i.bvid" />
                        <p v-else class="report-tab-empty">请先粘贴链接并点击「开始分析」，再查看本报告。</p>
                    </div>
                    <div class="danmaku-panel">
                    <div class="danmaku-header">
                        {{ sourceLabel }}列表 ({{ index === 5 ? filteredItems.length : currentItems.length }})
                    </div>
                    <!-- 语言暴力检测筛选按钮 -->
                    <div v-if="index === 5" class="filter-buttons">
                        <button 
                            @click="filterType = 'all'" 
                            :class="['filter-btn', filterType === 'all' ? 'active' : '']">
                            全部
                        </button>
                        <button 
                            @click="filterType = 'normal'" 
                            :class="['filter-btn', filterType === 'normal' ? 'active normal' : '']">
                            正常
                        </button>
                        <button 
                            @click="filterType = 'violence'" 
                            :class="['filter-btn', filterType === 'violence' ? 'active violence' : '']">
                            暴力
                        </button>
                    </div>
                    <div class="danmaku-grid">
                        <span class="grid-header">{{ sourceType === 'comments' ? '发布时间' : '时间' }}</span>
                        <span class="grid-header">{{ sourceLabel }}内容</span>
                        <span class="grid-header">{{ index === 5 ? '类型' : (sourceType === 'comments' ? '用户' : '发送时间') }}</span>
                        <template v-for="d in (index === 5 ? filteredItems : currentItems)" :key="d.id || d.rpid || d.idStr">
                            <template v-if="shouldRenderItem(d)">
                                <span class="grid-cell time">{{ formatItemPrimaryTime(d) }}</span>
                                <span 
                                    v-if="index === 5"
                                    :class="['grid-cell content', d.violence === 1 ? 'violence-text' : '']">
                                    {{ d.content }}
                                </span>
                                <span 
                                    v-else
                                    class="grid-cell content">
                                    {{ d.content }}
                                </span>
                                <span 
                                    v-if="index === 5"
                                    :class="['grid-cell type', d.violence === 1 ? 'violence-badge' : 'normal-badge']">
                                    {{ d.violence === 1 ? '暴力' : '正常' }}
                                </span>
                                <span 
                                    v-else
                                    class="grid-cell meta">
                                    {{ formatItemMeta(d) }}
                                </span>
                            </template>
                        </template>
                    </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import request from '@/utils/request'
import CombinedReportPanel from '@/components/CombinedReportPanel.vue'
const index = ref(0)
const tabs = ref([
    '视频信息',
    '发送量分析',
    '词云图分析',
    '用户分布',
    '情感占比分析',
    '语言暴力检测',
    '互动分析报告',
])
const sourceType = ref('danmaku')

const sourceMap = {
    danmaku: {
        label: '弹幕',
        apis: {
            line: 'get_danmaku_line',
            wordcloud: 'get_danmaku_wordcloud',
            userBar: 'get_danmaku_user_bar',
            pie: 'get_danmaku_pie',
            violenceData: 'get_video_danmaku_with_violence',
            violencePie: 'get_danmaku_violence_pie'
        }
    },
    comments: {
        label: '评论',
        apis: {
            line: 'get_comment_line',
            wordcloud: 'get_comment_wordcloud',
            userBar: 'get_comment_user_bar',
            pie: 'get_comment_pie',
            violenceData: 'get_video_comments_with_violence',
            violencePie: 'get_comment_violence_pie'
        }
    }
}

const sourceLabel = computed(() => sourceMap[sourceType.value].label)
const sourceApis = computed(() => sourceMap[sourceType.value].apis)

const getTabIcon = (tabName) => {
    const iconMap = {
        '视频信息': 'mdi:play-circle-outline',
        '发送量分析': 'mdi:chart-line',
        '词云图分析': 'mdi:cloud-outline',
        '用户分布': 'mdi:account-multiple-outline',
        '情感占比分析': 'mdi:chart-pie',
        '语言暴力检测': 'mdi:shield-alert-outline',
        '互动分析报告': 'mdi:file-chart-outline',
    }
    return iconMap[tabName] || 'mdi:circle-outline'
}

const getTabLabel = (tabName) => {
    if (tabName === '视频信息') return '视频及互动信息'
    if (tabName === '语言暴力检测') return `${sourceLabel.value}语言暴力检测`
    if (tabName === '互动分析报告') return '互动分析报告'
    return `${sourceLabel.value}${tabName}`
}
const filterType = ref('all')
function getFormtTime(dateTime, flag = true) {
    if (dateTime != null) {
        //若传入的dateTime为字符串类型，需要进行转换成数值，若不是无需下面注释代码
        //var time = parseInt(dateTime)
        var date = new Date(dateTime);
        //获取年份
        var YY = date.getFullYear();
        //获取月份
        var MM = (date.getMonth() + 1 < 10 ? '0' + (date.getMonth() + 1) : date.getMonth() + 1);
        //获取日期
        var DD = (date.getDate() < 10 ? '0' + date.getDate() : date.getDate());
        if (flag) { //flag为true，显示时分秒格式
            //获取小时
            var hh = (date.getHours() < 10 ? '0' + date.getHours() : date.getHours());
            //获取分
            var mm = (date.getMinutes() < 10 ? '0' + date.getMinutes() : date.getMinutes());
            ///获取秒
            var ss = (date.getSeconds() < 10 ? '0' + date.getSeconds() : date.getSeconds());
            //返回时间格式： 2020-11-09 13:14:52
            return MM + '-' + DD + ' ' + hh + ':' + mm;
        } else {
            //返回时间格式： 2020-11-09
            return YY + '-' + MM + '-' + DD;
        }
    } else {
        return "";
    }
}

function formateDuration(time) {
    time = parseInt(time)
    const h = parseInt(time / 3600)
    const minute = parseInt(time / 60 % 60)
    const second = Math.floor(time % 60)

    const hours = h < 10 ? '0' + h : h
    const formatSecond = second > 59 ? 59 : second
    return `${hours > 0 ? `${hours}:` : ''}${minute < 10 ? '0' + minute : minute}:${formatSecond < 10 ? '0' + formatSecond : formatSecond}`
}


const link = ref("")
const loading = ref(false)
const i = ref({})
const violenceDataLoaded = ref({
    danmaku: false,
    comments: false
}) // 标记弹幕/评论暴力检测数据是否已加载

const buildApi = (apiName) => {
    if (!i.value.bvid) return ''
    return `${apiName}?bvid=${i.value.bvid}`
}

const lineApi = computed(() => buildApi(sourceApis.value.line))
const wordcloudApi = computed(() => buildApi(sourceApis.value.wordcloud))
const userBarApi = computed(() => buildApi(sourceApis.value.userBar))
const pieApi = computed(() => buildApi(sourceApis.value.pie))
const violencePieApi = computed(() => buildApi(sourceApis.value.violencePie))
const currentViolenceLoaded = computed(() => violenceDataLoaded.value[sourceType.value])

const normalizeDanmaku = (list = []) => {
    return list
        .filter(x => x.progress)
        .sort((a, b) => a.progress - b.progress)
}

const normalizeComments = (list = []) => {
    return list
        .filter(x => x.content)
        .sort((a, b) => (b.ctime || 0) - (a.ctime || 0))
}

const currentDanmaku = computed(() => normalizeDanmaku(i.value.danmaku || []))
const currentComments = computed(() => normalizeComments(i.value.comments || []))

const currentItems = computed(() => {
    if (sourceType.value === 'comments') {
        return currentComments.value
    }
    return currentDanmaku.value
})

const formatNumber = (value) => {
    const num = Number(value || 0)
    return num.toLocaleString()
}

const formatRate = (value) => `${Number(value || 0).toFixed(2)}%`

const currentSummary = computed(() => {
    if (sourceType.value === 'comments') {
        return i.value.comment_violence_summary || {}
    }
    return i.value.violence_summary || {}
})

const sourceCards = computed(() => {
    const total = currentItems.value.length
    const officialTotal = sourceType.value === 'comments'
        ? (i.value.comment_total || i.value.stat?.reply || total)
        : (i.value.total || total)
    const riskCount = sourceType.value === 'comments'
        ? (currentSummary.value.violence_comments || currentItems.value.filter(d => d.violence === 1).length)
        : (currentSummary.value.violence_danmaku || currentItems.value.filter(d => d.violence === 1).length)
    const ratio = currentSummary.value.risk_ratio || (total ? (riskCount / total) * 100 : 0)

    return [
        {
            label: `${sourceLabel.value}样本`,
            value: formatNumber(total),
            icon: sourceType.value === 'comments' ? 'mdi:comment-text-multiple-outline' : 'mdi:message-processing-outline',
            tone: 'strong'
        },
        /*{
            label: sourceType.value === 'comments' ? '站内评论量' : '站内弹幕量',
            value: formatNumber(officialTotal),
            icon: 'mdi:chart-box-outline',
            tone: 'calm'
        },*/
        {
            label: `风险${sourceLabel.value}`,
            value: formatNumber(riskCount),
            icon: 'mdi:alert-circle-outline',
            tone: riskCount ? 'danger' : 'calm'
        },
        {
            label: '风险比例',
            value: formatRate(ratio),
            icon: 'mdi:percent-outline',
            tone: 'accent'
        }
    ]
})

// 筛选后的内容列表（用于语言暴力检测）
const filteredItems = computed(() => {
    let items = [...currentItems.value]
    
    if (filterType.value === 'normal') {
        items = items.filter(d => d.violence === 0 || d.violence === undefined)
    } else if (filterType.value === 'violence') {
        items = items.filter(d => d.violence === 1)
    }
    return items
})

const shouldRenderItem = (item) => {
    return sourceType.value === 'comments' ? Boolean(item.content) : Boolean(item.progress)
}

const formatItemPrimaryTime = (item) => {
    if (sourceType.value === 'comments') {
        return item.ctime ? getFormtTime(item.ctime * 1000) : ''
    }
    return formateDuration((item.progress || 0) / 1000)
}

const formatItemMeta = (item) => {
    if (sourceType.value === 'comments') {
        const user = item.uname || item.mid || '匿名用户'
        return `${user}${item.like ? ` · ${item.like}赞` : ''}`
    }
    return item.ctime ? getFormtTime(item.ctime * 1000) : ''
}

// 加载暴力检测数据
const loadViolenceData = async () => {
    const type = sourceType.value
    if (violenceDataLoaded.value[type] || !i.value.bvid) return
    
    try {
        loading.value = true
        console.log(`开始加载${sourceLabel.value}暴力检测数据，bvid:`, i.value.bvid)
        const result = await request.get(`${sourceApis.value.violenceData}?bvid=${i.value.bvid}`)
        console.log('收到响应:', result)
        
        if (type === 'comments' && result && result.comments) {
            i.value.comments = normalizeComments(result.comments)
            i.value.comment_violence_summary = result.comment_violence_summary
            violenceDataLoaded.value.comments = true
            console.log('评论暴力检测数据加载成功，共', i.value.comments.length, '条评论')
        } else if (type === 'danmaku' && result && result.danmaku) {
            i.value.danmaku = normalizeDanmaku(result.danmaku)
            i.value.violence_summary = result.violence_summary
            violenceDataLoaded.value.danmaku = true
            console.log('弹幕暴力检测数据加载成功，共', i.value.danmaku.length, '条弹幕')
        } else {
            console.error('返回数据格式错误:', result)
            throw new Error('返回数据格式错误')
        }
    } catch (error) {
        console.error('加载暴力检测数据失败:', error)
        console.error('错误详情:', {
            message: error.message,
            response: error.response,
            status: error.response?.status,
            data: error.response?.data
        })
        let errorMsg = '未知错误'
        if (error.response?.data?.error) {
            errorMsg = error.response.data.error
        } else if (error.response?.data) {
            errorMsg = JSON.stringify(error.response.data)
        } else if (error.message) {
            errorMsg = error.message
        }
        alert(`加载暴力检测数据失败: ${errorMsg}\n\n状态码: ${error.response?.status || 'N/A'}\n\n可能的原因：\n1. 模型文件未正确加载\n2. 服务器资源不足\n3. 网络连接问题\n4. 请求超时（检测可能需要较长时间）`)
    } finally {
        loading.value = false
    }
}

// 监听维度切换
const handleDimensionChange = (newIndex) => {
    index.value = newIndex
    // 如果切换到语言暴力检测维度，且数据未加载，则加载数据
    if (newIndex === 5 && !currentViolenceLoaded.value) {
        loadViolenceData()
    }
}

const setSource = (type) => {
    if (sourceType.value === type) return
    sourceType.value = type
    filterType.value = 'all'
    if (index.value === 5 && !currentViolenceLoaded.value) {
        loadViolenceData()
    }
}

const doAnalyse = async () => {
    const result = link.value.match(/https:\/\/www.bilibili.com\/video\/([a-zA-Z0-9]+)/)
    if (!result) {
        alert("不是正确的B站视频链接，请重新输入")
    } else {
        localStorage.setItem("link", link.value)
        const bvid = result[1]
        try {
            index.value = 0
            filterType.value = 'all'
            violenceDataLoaded.value = { danmaku: false, comments: false } // 重置暴力检测数据标记
            loading.value = true
            // 使用基础分析API，后端会同时缓存弹幕和评论
            const result = await request.get(`get_video_danmaku?bvid=${bvid}`)
            result.danmaku = normalizeDanmaku(result.danmaku || [])
            result.comments = normalizeComments(result.comments || [])
            i.value = result
        } finally {
            loading.value = false
        }
    }
}
const link_cache = localStorage.getItem("link")
if (link_cache) {
    link.value = link_cache
    doAnalyse()
}
</script>

<style lang="scss" scoped>
.analyse-page {
    --deep: #425d5f;
    --soft: #bacacb;
    --paper: #f8f7f2;
    --accent: #faa943;
    --accent-dark: #f08b2a;
    --bg: #f7f6f1;
    min-height: calc(100vh - 80px);
    height: calc(100vh - 80px);
    max-height: calc(100vh - 80px);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    position: relative;
}

.page-layout {
    display: flex;
    flex: 1;
    min-height: 0;
    overflow: hidden;
    position: relative;
}

.dimension-sidebar {
    flex-shrink: 0;
    width: 220px;
    background: linear-gradient(180deg, var(--deep), #294d61);
    border-right: 2px solid var(--paper);
    padding: 16px 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
    height: calc(100vh - 80px);
    position: fixed;
    top: 80px;
    left: 0;
    overflow-y: auto;
    z-index: 10;
}

.content-area {
    flex: 1;
    margin-left: 220px;
    display: flex;
    flex-direction: column;
    background:
        linear-gradient(180deg, rgba(255, 255, 255, 0.45), rgba(247, 246, 241, 0)),
        var(--bg);
    padding: 24px;
    gap: 18px;
    overflow-y: auto;
    min-height: calc(100vh - 80px);
}

/* 互动分析报告：与其他模块同高，700px 内容区自身滚动 */
.chart-container.report-tab {
    display: flex;
    flex-direction: column;
    overflow: hidden;
    padding: 18px 20px;
}

.chart-container.report-tab :deep(.combined-panel) {
    flex: 1 1 auto;
    min-height: 0 !important;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}

.chart-container.report-tab :deep(.combined-body) {
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    padding-right: 6px;
}

.search-bar {
    display: flex;
    gap: 12px;
    align-items: center;
    background: white;
    padding: 16px 24px;
    border-radius: 14px;
    border: 1px solid rgba(66, 93, 95, 0.08);
    box-shadow: 0 12px 30px rgba(66, 93, 95, 0.08);
}

.link-input {
    flex: 1;
    padding: 12px 20px;
    border: 2px solid rgba(186, 202, 203, 0.3);
    border-radius: 12px;
    background: rgba(248, 247, 242, 0.5);
    font-size: 14px;
    color: #2f3e47;
    transition: all 0.2s;
    
    &:focus {
        outline: none;
        border-color: var(--accent);
        background: white;
        box-shadow: 0 0 0 3px rgba(250, 169, 67, 0.1);
    }
    
    &::placeholder {
        color: #7b8ba5;
    }
}

.analyse-btn {
    padding: 12px 28px;
    background: linear-gradient(135deg, var(--accent), var(--accent-dark));
    color: white;
    border: none;
    border-radius: 12px;
    font-weight: 600;
    font-size: 15px;
    cursor: pointer;
    box-shadow: 0 8px 20px rgba(250, 169, 67, 0.3);
    transition: all 0.2s;
    
    &:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 28px rgba(250, 169, 67, 0.4);
    }
}

.source-switcher {
    display: inline-flex;
    flex-shrink: 0;
    padding: 4px;
    border-radius: 14px;
    background: rgba(66, 93, 95, 0.08);
    border: 1px solid rgba(66, 93, 95, 0.12);
}

.source-option {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 8px 12px;
    border: none;
    border-radius: 10px;
    background: transparent;
    color: #556d6f;
    font-size: 13px;
    cursor: pointer;
    transition: all 0.2s;

    &:hover {
        color: var(--deep);
        background: rgba(255, 255, 255, 0.65);
    }

    &.active {
        color: white;
        background: var(--deep);
        box-shadow: 0 6px 14px rgba(66, 93, 95, 0.18);
    }
}

.insight-strip {
    display: grid;
    grid-template-columns: repeat(3, minmax(150px, 1fr));
    gap: 30px;
}

.insight-card {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 82px;
    padding: 16px;
    border-radius: 14px;
    background: white;
    border: 1px solid rgba(66, 93, 95, 0.08);
    box-shadow: 0 12px 28px rgba(66, 93, 95, 0.07);
    position: relative;
    overflow: hidden;

    &::before {
        content: "";
        position: absolute;
        left: 0;
        top: 14px;
        bottom: 14px;
        width: 4px;
        border-radius: 0 4px 4px 0;
        background: var(--deep);
    }

    &.accent::before {
        background: var(--accent);
    }

    &.danger::before {
        background: #e45d48;
    }

    &.calm::before {
        background: #6bb89d;
    }

    &.soft::before {
        background: #7E9495;
    }

    p {
        color: #6d7f82;
        font-size: 13px;
        margin: 0 0 4px;
    }

    strong {
        color: #263b3e;
        font-size: 24px;
        line-height: 1;
    }
}

.insight-icon {
    width: 42px;
    height: 42px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: white;
    background: linear-gradient(135deg, var(--deep), #5f7677);
    font-size: 22px;
    flex-shrink: 0;
}

.insight-card.accent .insight-icon {
    background: linear-gradient(135deg, var(--accent), var(--accent-dark));
}

.insight-card.danger .insight-icon {
    background: linear-gradient(135deg, #e45d48, #bd3f32);
}

.insight-card.calm .insight-icon {
    background: linear-gradient(135deg, #6bb89d, #3b8f79);
}

.insight-card.soft .insight-icon {
    background: linear-gradient(135deg, #7E9495, #5F7677);
}

.main-content {
    display: flex;
    gap: 24px;
    flex: 1;
    min-height: 0;
}

.chart-container {
    flex: 1;
    /* 与 .danmaku-panel（700px）保持同高，所有维度看起来对齐 */
    height: 700px;
    background: white;
    border-radius: 14px;
    padding: 24px;
    border: 1px solid rgba(66, 93, 95, 0.08);
    box-shadow: 0 18px 42px rgba(66, 93, 95, 0.08);
    box-sizing: border-box;
    min-width: 0;
    overflow: hidden;
}

/* VueEcharts 组件根 div 内联了 height:700px，会撑破 chart-container 的内容区导致下沿越界。
   在 Analyse 内强制让它撑满父容器内容区（chart-container 已是 700px）。 */
.chart-container :deep(.echarts-root) {
    height: 100% !important;
    min-height: 0 !important;
}

/* 视频信息页：让播放器与右侧弹幕列表（700px）等高 */
.chart-container--video {
    display: flex;
    flex-direction: column;
    gap: 14px;
    height: 700px;
}

.chart-container--video .video-hero {
    margin-bottom: 0;
    flex: 0 0 auto;
}

.chart-container--video .video-wrapper {
    flex: 1 1 auto;
    width: 100%;
    height: auto;
    min-height: 0;
    padding-bottom: 0;
    position: relative;
}

.report-tab-empty {
    margin: 0;
    padding: 48px 24px;
    text-align: center;
    color: #7b8ba5;
    font-size: 15px;
}

.video-hero {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 24px;
    margin-bottom: 20px;
}

.video-title {
    font-size: 24px;
    font-weight: 700;
    color: #2f3e47;
    margin-bottom: 12px;
}

.video-duration {
    color: #7b8ba5;
    margin: 0;
    font-size: 14px;
}

.video-stat-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(90px, 1fr));
    gap: 10px;
    flex: 0 0 360px;
}

.video-stat {
    min-height: 72px;
    border-radius: 12px;
    background: #f8f7f2;
    border: 1px solid rgba(186, 202, 203, 0.4);
    padding: 12px;

    span {
        display: block;
        color: #6d7f82;
        font-size: 12px;
        margin-bottom: 8px;
    }

    strong {
        color: var(--deep);
        font-size: 20px;
        line-height: 1;
    }
}

.video-wrapper {
    position: relative;
    width: 100%;
    padding-bottom: 56.25%; /* 16:9 宽高比 */
    height: 0;
    overflow: hidden;
    border-radius: 12px;
    background: #000;
}

.video-player {
    position: absolute;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    border: none;
    border-radius: 12px;
}

.loading-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-height: 400px;
}

.loading-text {
    color: #7b8ba5;
    margin-bottom: 20px;
    font-size: 16px;
}

.spinner {
    width: 48px;
    height: 48px;
    border: 4px solid rgba(66, 93, 95, 0.1);
    border-top-color: var(--accent);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
}

@keyframes spin {
    to { transform: rotate(360deg); }
}

.chart-full {
    width: 100%;
    height: 100%;
    min-height: 0;
}

.danmaku-panel {
    width: 460px;
    flex-shrink: 0;
    /* 与 VueEcharts 组件硬编码高度（700px）对齐，避免列表比图表短 */
    height: 700px;
    background: white;
    border-radius: 14px;
    overflow: hidden;
    border: 1px solid rgba(66, 93, 95, 0.08);
    box-shadow: 0 18px 42px rgba(66, 93, 95, 0.08);
    display: flex;
    flex-direction: column;
}

.dimension-item {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 20px;
    background: transparent;
    border: none;
    color: rgba(255, 255, 255, 0.75);
    cursor: pointer;
    transition: all 0.2s;
    text-align: left;
    font-size: 14px;
    
    &:hover {
        background: rgba(255, 255, 255, 0.08);
        color: rgba(255, 255, 255, 0.9);
    }
    
    &.active {
        background: rgba(248, 247, 242, 0.25);
        color: white;
        border-radius: 8px;
        margin: 0 8px;
        font-weight: 500;
    }
}

.dimension-icon {
    font-size: 20px;
    flex-shrink: 0;
}

.dimension-text {
    flex: 1;
}

.danmaku-header {
    background: linear-gradient(135deg, var(--deep), #294d61);
    color: white;
    padding: 16px;
    text-align: center;
    font-weight: 700;
    font-size: 18px;
}

.filter-buttons {
    display: flex;
    gap: 8px;
    padding: 12px;
    background: var(--paper);
    border-bottom: 1px solid rgba(66, 93, 95, 0.1);
}

.filter-btn {
    flex: 1;
    padding: 8px 12px;
    border-radius: 12px;
    border: 1px solid rgba(66, 93, 95, 0.2);
    background: white;
    color: #2f3e47;
    font-size: 13px;
    cursor: pointer;
    transition: all 0.2s;
    
    &:hover {
        background: rgba(66, 93, 95, 0.05);
    }
    
    &.active {
        background: var(--deep);
        color: white;
        border-color: var(--deep);
        
        &.normal {
            background: #4caf50;
            border-color: #4caf50;
        }
        
        &.violence {
            background: #f44336;
            border-color: #f44336;
        }
    }
}

.danmaku-grid {
    display: grid;
    grid-template-columns: 100px 1fr 120px;
    padding: 16px;
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    gap: 10px 12px;
    background: linear-gradient(180deg, #ffffff, #fbfaf6);
}

.grid-header {
    font-size: 13px;
    font-weight: 700;
    color: #2f3e47;
    padding-bottom: 8px;
    border-bottom: 2px solid rgba(66, 93, 95, 0.1);
}

.grid-cell {
    font-size: 13px;
    padding: 8px 0;
    color: #556d6f;
    
    &.time {
        color: #7b8ba5;
    }

    &.meta {
        color: #6d7f82;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    
    &.content {
        word-break: break-word;
        line-height: 1.5;
        background: rgba(248, 247, 242, 0.55);
        border-radius: 10px;
        padding: 8px 10px;
        
        &.violence-text {
            color: #f44336;
            font-weight: 600;
        }
    }
    
    &.type {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        text-align: center;
        padding: 4px 8px;
        border-radius: 8px;
        font-size: 12px;
        min-height: 28px; /* 确保无论内容多少都能垂直居中 */
        
        &.normal-badge {
            background: rgba(76, 175, 80, 0.15);
            color: #4caf50;
        }
        
        &.violence-badge {
            background: rgba(244, 67, 54, 0.15);
            color: #f44336;
        }
    }
}

@media (max-width: 1320px) {
    .main-content {
        flex-direction: column;
    }

    .danmaku-panel {
        width: 100%;
        height: 480px;
    }
}

@media (max-width: 980px) {
    .content-area {
        margin-left: 0;
        padding: 16px;
    }

    .dimension-sidebar {
        position: relative;
        top: 0;
        width: 100%;
        height: auto;
        flex-direction: row;
        overflow-x: auto;
    }

    .page-layout {
        flex-direction: column;
    }

    .search-bar {
        flex-wrap: wrap;
    }

    .link-input {
        min-width: 100%;
    }

    .insight-strip {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .video-hero {
        flex-direction: column;
    }

    .video-stat-grid {
        width: 100%;
        flex-basis: auto;
    }
}

@media (max-width: 640px) {
    .insight-strip,
    .video-stat-grid {
        grid-template-columns: 1fr;
    }

    .danmaku-grid {
        grid-template-columns: 82px 1fr 86px;
        padding: 12px;
    }
}
</style>
