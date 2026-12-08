<template>
  <div class="echarts-root" style="width: 100%; height: 700px" ref="el"></div>
</template>

<script lang="ts" setup>
import { ElLoading } from 'element-plus'
import { onMounted, onUnmounted, ref, watch } from "vue";
import request from "@/utils/request";
const props = defineProps(["api", "option"]);
const el = ref(null);
let chart: any = null;
let switchTimer: any = null;
let currentOption: any = null;

const decorateOption = (opt: any) => {
  if (!opt || typeof opt !== 'object') return opt;

  const palette = ['#425d5f', '#faa943', '#6bb89d', '#7E9495', '#f08b2a', '#a3c7c9'];
  opt.backgroundColor = opt.backgroundColor || 'transparent';
  opt.color = opt.color || palette;
  opt.textStyle = {
    color: '#2f3e47',
    fontFamily: 'Inter, "PingFang SC", "Microsoft YaHei", sans-serif',
    ...(opt.textStyle || {})
  };
  // pyecharts 输出的 title 是数组（如 [{ text, left }]），直接展开会变成 {0: {...}} 丢掉 text
  const rawTitle = Array.isArray(opt.title) ? (opt.title[0] || {}) : (opt.title || {});
  opt.title = {
    left: 'center',
    top: 8,
    textStyle: {
      color: '#2f3e47',
      fontSize: 16,
      fontWeight: 700
    },
    subtextStyle: {
      color: '#7b8ba5',
      fontSize: 11
    },
    ...rawTitle
  };
  const titleHasText = Boolean(opt.title.text);
  const hasAxis = Boolean(opt.xAxis || opt.yAxis);
  const userTooltip = opt.tooltip || {};
  opt.tooltip = {
    trigger: hasAxis ? 'axis' : 'item',
    confine: true,
    ...userTooltip,
    // 自定义视觉样式放在最后，避免被 pyecharts 默认配置覆盖导致难看
    backgroundColor: 'rgba(41, 77, 97, 0.95)',
    borderWidth: 0,
    borderRadius: 10,
    padding: [10, 14],
    textStyle: {
      color: '#fff',
      fontSize: 13,
      fontFamily: 'Inter, "PingFang SC", "Microsoft YaHei", sans-serif',
      ...(userTooltip.textStyle || {})
    },
    axisPointer: {
      type: 'line',
      lineStyle: { color: '#faa943', width: 1, type: 'dashed' },
      label: {
        backgroundColor: '#faa943',
        color: '#fff',
        fontWeight: 600,
        borderRadius: 6,
        padding: [4, 8]
      },
      ...(userTooltip.axisPointer || {})
    },
    extraCssText: 'box-shadow: 0 12px 28px rgba(31, 45, 51, 0.3);'
  };
  if (hasAxis) {
    const decorateAxis = (axis: any) => {
      if (!axis || typeof axis !== 'object') return axis;
      return {
        ...axis,
        axisLine: { lineStyle: { color: '#bacacb' }, ...(axis.axisLine || {}) },
        axisTick: { lineStyle: { color: '#bacacb' }, ...(axis.axisTick || {}) },
        axisLabel: { color: '#6d7f82', ...(axis.axisLabel || {}) },
        nameTextStyle: { color: '#6d7f82', ...(axis.nameTextStyle || {}) },
        splitLine: { lineStyle: { color: 'rgba(186, 202, 203, 0.28)' }, ...(axis.splitLine || {}) }
      };
    };
    opt.xAxis = Array.isArray(opt.xAxis) ? opt.xAxis.map(decorateAxis) : decorateAxis(opt.xAxis);
    opt.yAxis = Array.isArray(opt.yAxis) ? opt.yAxis.map(decorateAxis) : decorateAxis(opt.yAxis);
    opt.grid = {
      left: 58,
      right: 58,
      top: titleHasText ? 60 : 40,
      bottom: 72,
      containLabel: true,
      ...(opt.grid || {})
    };
  }
  return opt;
};

const load = () => {
  if (props.api) {
    const loading = ElLoading.service({
      lock: true,
      text: '图表加载中',
      background: 'rgba(255, 255, 255, 0.7)',
    })
    request.get(props.api).then((res) => {
      loading.close()
      
      // 清除之前的定时器
      if (switchTimer) {
        clearInterval(switchTimer);
        switchTimer = null;
      }
      
      // 检查是否是动态切换配置（语言暴力分析：散点 ↔ 柱状）
      if (res && res.scatterOption && res.barOption && res.autoSwitch) {
        // 初始显示散点图（和 try.html demo 保持一致）
        let showingScatter = true;
        res.scatterOption = decorateOption(res.scatterOption);
        res.barOption = decorateOption(res.barOption);
        currentOption = res.scatterOption;
        chart.clear();
        chart.setOption(currentOption, true);
        chart.resize();

        // 设置自动切换
        if (res.autoSwitch) {
          const interval = res.switchInterval || 5000;
          switchTimer = setInterval(() => {
            showingScatter = !showingScatter;
            currentOption = showingScatter ? res.scatterOption : res.barOption;
            chart.setOption(currentOption, true);
          }, interval);
        }
      } else {
        // 普通图表配置
        const applyOption = (opt: any) => {
          let finalOpt = opt;

          // 特殊处理：词云图（pyecharts + echarts-wordcloud@2 容易因为样式不兼容导致空白）
          if (opt && Array.isArray(opt.series)) {
            const wc = opt.series.find((s: any) => s && s.type === 'wordCloud');
            if (wc) {
              // 只抽取必要字段，构造一份最简单且稳定的词云配置
              const wcData = Array.isArray(wc.data) ? wc.data : [];
              // 颜色调色盘：以主题配色为主，辅以少量邻近色做点缀
              const palette = [
                '#425d5f', '#425d5f',            // 主题深色
                '#bacacb', '#bacacb',           // 主题柔和灰
                '#7E9495', '#5F7677',           // 冷灰 / 深蓝灰
                '#faa943', '#f08b2a', '#ff8a00', // 主题橙系
                '#f6c27a', '#ffd79a',           // 浅橙 / 米色
                // 蓝绿系：适当提高出现频率，让它更明显一点
                '#8fb3b5', '#8fb3b5', '#a3c7c9', '#a3c7c9'
              ];
              finalOpt = {
                animation: false,
                title: opt.title || {},
                tooltip: opt.tooltip || { show: true },
                series: [
                  {
                    type: 'wordCloud',
                    shape: wc.shape || 'circle',
                    gridSize: wc.gridSize || 8,
                    rotationRange: wc.rotationRange || [-90, 90],
                    sizeRange: wc.sizeRange || [14, 80],
                    textStyle: {
                      // 在主题色系里随机取色，深色 & 橙色权重更高
                      color: () => {
                        const idx = Math.floor(Math.random() * palette.length);
                        return palette[idx];
                      }
                    },
                    data: wcData
                  }
                ]
              };
            }
          }

          finalOpt = decorateOption(finalOpt);
          chart.clear();
          if (typeof window !== 'undefined') {
            (window as any).__lastOption = finalOpt;
          }
          chart.setOption(finalOpt);
        };

        if (typeof res === "string") {
          let no = eval("(" + res + ")");
          applyOption(no);
        } else {
          applyOption(res);
        }
        chart.resize();
      }
    });
  } else {
    if (typeof props.option === "string") {
      let no = eval("(" + props.option + ")");
      no = decorateOption(no);
      chart.clear();
      if (typeof window !== "undefined") {
        (window as any).__lastOption = no;
      }
      chart.setOption(no);
    } else {
      if (props.option) {
        const finalOpt = decorateOption(props.option);
        chart.clear();
        if (typeof window !== "undefined") {
          (window as any).__lastOption = finalOpt;
        }
        chart.setOption(finalOpt);
        setTimeout(chart.resize, 100);
      }
    }
  }
};
watch(
  () => props.api,
  () => {
    load();
  }
);
watch(
  () => props.option,
  () => {
    load();
  },
  {
    deep: true,
  }
);
onMounted(() => {
  chart = echarts.init(el.value as unknown as HTMLElement, "white", {
    renderer: "canvas",
  });
  window.addEventListener("resize", () => {
    chart.resize();
  });
  load();
});

// 组件卸载时清除定时器
onUnmounted(() => {
  if (switchTimer) {
    clearInterval(switchTimer);
    switchTimer = null;
  }
});
</script>
