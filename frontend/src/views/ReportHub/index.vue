<template>
  <div class="hub-page">
    <header class="hub-header">
      <h1>报告中心</h1>
      <p>选择一种报告生成方式。两种模式均支持导出 PDF、Markdown、JSON；均不依赖大模型 API。</p>
    </header>
    <div class="cards">
      <router-link class="card" to="/report">
        <div class="card-icon data">
          <iconify icon="mdi:view-dashboard-outline" />
        </div>
        <h2>数据聚合报告</h2>
        <p>与「视频分析」中「互动分析报告」一致：卡片式指标、关键词、时间分段条形示意、高赞评论与风险样例，PDF 尽量还原页面结构并含简易条形图。</p>
        <span class="cta">进入 →</span>
      </router-link>
      <router-link class="card" to="/report-template">
        <div class="card-icon narrative">
          <iconify icon="mdi:text-box-multiple-outline" />
        </div>
        <h2>模板叙事报告</h2>
        <p>
          固定 Jinja2 章节（执行摘要、数据表、情感、风险、加权得分与治理建议）+ 运行时填充占位符，适合答辩与留档；正文为连续叙述，可一键导出。
        </p>
        <span class="cta">进入 →</span>
      </router-link>
    </div>
  </div>
</template>

<script setup></script>

<style lang="scss" scoped>
.hub-page {
  min-height: calc(100vh - 80px);
  padding: 32px 24px 48px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.5), #f7f6f1);
}

.hub-header {
  max-width: 880px;
  margin: 0 auto 28px;
  h1 {
    margin: 0 0 10px;
    font-size: 26px;
    color: #2f3e47;
  }
  p {
    margin: 0;
    font-size: 15px;
    color: #6d7f82;
    line-height: 1.6;
  }
}

.cards {
  max-width: 960px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 24px;
  @media (max-width: 820px) {
    grid-template-columns: 1fr;
  }
}

.card {
  display: block;
  text-decoration: none;
  color: inherit;
  background: #fff;
  border-radius: 16px;
  padding: 24px 22px 20px;
  border: 1px solid rgba(66, 93, 95, 0.1);
  box-shadow: 0 14px 36px rgba(66, 93, 95, 0.1);
  transition: transform 0.2s, box-shadow 0.2s;
  &:hover {
    transform: translateY(-4px);
    box-shadow: 0 20px 44px rgba(66, 93, 95, 0.14);
  }
}

.card-icon {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  color: #fff;
  margin-bottom: 14px;
  &.data {
    background: linear-gradient(135deg, #425d5f, #5f7d8c);
  }
  &.narrative {
    background: linear-gradient(135deg, #faa943, #f08b2a);
  }
}

.card h2 {
  margin: 0 0 10px;
  font-size: 18px;
  color: #294d61;
}

.card p {
  margin: 0 0 14px;
  font-size: 14px;
  color: #6d7f82;
  line-height: 1.55;
}

.cta {
  font-size: 14px;
  font-weight: 700;
  color: #f08b2a;
}
</style>
