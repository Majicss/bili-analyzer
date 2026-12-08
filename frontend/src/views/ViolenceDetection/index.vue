<template>
    <div v-cloak>
        <div class="bg-gray-100 px-5 py-5">
            <div class="flex items-center gap-5">
                <a href="https://www.bilibili.com/" target="_blank"><img src="@/assets/BILIBILI_LOGO.png"
                        class="w-50px" /></a>
                <input type="text" v-model="link" class="border-2px border-gray-200 w-600px p-1 pl-2 rounded search-input"
                    placeholder="请粘贴B站视频链接，例如: https://www.bilibili.com/video/BV1ua411p7iA/" />
                <button class="bg-gray-800 text-white px-10 py-1 rounded hover:bg-gray-500" @click="doAnalyse">语言暴力检测</button>
            </div>
        </div>
        <div class="w-97vw mx-auto mt-5 flex gap-5 items-start" v-loading="loading">
            <!-- 左侧图表区域 -->
            <div class="flex-grow flex flex-col gap-5">
                <vue-echarts v-if="i.bvid" :api="`get_danmaku_violence_pie?bvid=${i.bvid}`" class="flex-grow" />
            </div>
            
            <!-- 右侧弹幕列表区域 -->
            <div class="w-500px flex-shrink-0 shadow">
                <div class="bg-gray-100 rounded text-center text-lg font-bold py-2"
                    style="border-end-start-radius: 0; border-end-end-radius: 0;">
                    弹幕列表 ({{ filteredDanmaku.length }})
                </div>
                <!-- 筛选按钮 -->
                <div class="flex gap-2 p-2 bg-gray-50 border-b">
                    <button 
                        @click="filterType = 'all'" 
                        :class="['px-4 py-1 rounded text-sm', filterType === 'all' ? 'bg-blue-500 text-white' : 'bg-gray-200 text-gray-700']">
                        全部
                    </button>
                    <button 
                        @click="filterType = 'normal'" 
                        :class="['px-4 py-1 rounded text-sm', filterType === 'normal' ? 'bg-green-500 text-white' : 'bg-gray-200 text-gray-700']">
                        正常
                    </button>
                    <button 
                        @click="filterType = 'violence'" 
                        :class="['px-4 py-1 rounded text-sm', filterType === 'violence' ? 'bg-red-500 text-white' : 'bg-gray-200 text-gray-700']">
                        暴力
                    </button>
                </div>
                <div class="grid grid-cols-5 p-2 overflow-auto max-h-600px gap-1">
                    <span class="text-sm text-gray-500 col-span-1 font-bold">时间</span>
                    <span class="text-sm text-gray-500 col-span-3 font-bold">弹幕内容</span>
                    <span class="text-sm text-gray-500 col-span-1 font-bold">类型</span>
                    <template v-for="d in filteredDanmaku" :key="d.id">
                        <template v-if="d.progress">
                            <span class="text-sm text-gray-500 col-span-1">{{ formateDuration(d.progress / 1000) }}</span>
                            <span 
                                :class="['text-sm col-span-3 truncate', d.violence === 1 ? 'text-red-600 font-semibold' : 'text-gray-700']">
                                {{ d.content }}
                            </span>
                            <span 
                                :class="['text-sm col-span-1 text-center rounded px-2 py-1', d.violence === 1 ? 'bg-red-100 text-red-700' : 'bg-green-100 text-green-700']">
                                {{ d.violence === 1 ? '暴力' : '正常' }}
                            </span>
                        </template>
                    </template>
                </div>
            </div>
        </div>
    </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router';
import request from '@/utils/request'
import VueEcharts from '@/components/VueEcharts/index.vue'

const filterType = ref('all')
const router = useRouter()
const link = ref("")
const loading = ref(false)
const i = ref({})

function formateDuration(time) {
    time = parseInt(time)
    const h = parseInt(time / 3600)
    const minute = parseInt(time / 60 % 60)
    const second = Math.floor(time % 60)

    const hours = h < 10 ? '0' + h : h
    const formatSecond = second > 59 ? 59 : second
    return `${hours > 0 ? `${hours}:` : ''}${minute < 10 ? '0' + minute : minute}:${formatSecond < 10 ? '0' + formatSecond : formatSecond}`
}

// 筛选后的弹幕列表
const filteredDanmaku = computed(() => {
    if (!i.value.danmaku) return []
    let danmakuList = i.value.danmaku.filter(x => x.progress)
    
    if (filterType.value === 'normal') {
        danmakuList = danmakuList.filter(d => d.violence === 0 || d.violence === undefined)
    } else if (filterType.value === 'violence') {
        danmakuList = danmakuList.filter(d => d.violence === 1)
    }
    
    // 按时间排序
    danmakuList.sort((a, b) => a.progress - b.progress)
    return danmakuList
})

const doAnalyse = async () => {
    const result = link.value.match(/https:\/\/www.bilibili.com\/video\/([a-zA-Z0-9]+)/)
    if (!result) {
        alert("不是正确的B站视频链接，请重新输入")
    } else {
        localStorage.setItem("violence_link", link.value)
        const bvid = result[1]
        try {
            filterType.value = 'all'
            loading.value = true
            const result = await request.get(`get_video_danmaku_with_violence?bvid=${bvid}`)
            result.danmaku = result.danmaku.filter(x => x.progress)
            result.danmaku.sort((a, b) => a.progress - b.progress)
            i.value = result
        } finally {
            loading.value = false
        }
    }
}

const link_cache = localStorage.getItem("violence_link")
if (link_cache) {
    link.value = link_cache
    doAnalyse()
}
</script>

<style lang="scss" scoped>
.active {
    backdrop-filter: brightness(0.8);
}

.search-input {
    &:focus {
        @apply outline-sky-500
    }
}
</style>

