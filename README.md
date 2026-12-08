# BiliAnalyzer｜B 站 UGC 洞察实验室

看视频时，弹幕可能在某个镜头突然刷屏；翻到评论区，大家又在争论另一件事。BiliAnalyzer 把这两部分放在同一页里。贴上视频链接，就能沿着时间轴找弹幕高峰，再看评论里反复出现的词和观点。

[▶ 观看答辩与演示视频](docs/defense-demo.md) · 全长 8:49，想直接看操作，可以跳到 4:48。

<img src="images/01-homepage-dashboard.png" alt="BiliAnalyzer 首页总览" width="800">

## 从一条视频开始

粘贴链接，点「开始分析」。首页会留下这次分析的记录，打开视频详情就能切换弹幕和评论。想知道哪里突然热闹起来，就先看发送量曲线；想弄清大家争论什么，再看词云和原文。

弹幕按**视频进度**统计，评论按**发布时间**统计。两条时间轴各管一件事，所以分别画图。页面也区分平台显示的评论总数和实际采集到的样本数；图表和报告用的是后者。

<img src="images/02-video-analysis.png" alt="视频分析页：图表和互动文本" width="800">

<details>
<summary>更多界面：登录、时间曲线、词云、用户分布和情感占比</summary>

<img src="images/08-login.png" alt="登录界面" width="800">

<img src="images/03-danmaku-volume.png" alt="弹幕发送量随视频进度的变化" width="800">

<img src="images/11-comment-volume.png" alt="评论量随发布时间的变化" width="800">

<img src="images/09-comment-wordcloud.png" alt="评论词云" width="800">

<img src="images/10-danmaku-user-distribution.png" alt="弹幕用户分布" width="800">

<img src="images/04-sentiment-analysis.png" alt="弹幕情感占比" width="800">

</details>

## 怎么看风险结果

分析页可以按风险筛选文本，点开一条就能对照原文和模型评分。吐槽、引用和反讽容易被误判，所以评分适合帮人挑出要复看的内容，不当作审核结论。

情感分析优先用百度 NLP，未配置或调用失败时回退到本地 SnowNLP。攻击性语言检测使用在 COLDataset 上微调的中文 RoBERTa；配置了 OpenAI API 密钥后，还可以使用文本审核功能。

<img src="images/05-violence-detection.png" alt="风险概率分布和弹幕筛选" width="800">

<details>
<summary>查看评论风险分析示例</summary>

<img src="images/12-comment-violence.png" alt="评论风险分析与样本数" width="800">

</details>

## 把分析带走

报告中心有数据聚合、模板叙事和综合报告三种版式。预览时可以看到视频概况、关键词、风险比例和样本摘录，确认后再导出 PDF、Markdown 或 JSON。重复查看同一条视频时，报告可以复用 SQLite 里的分析结果。

<img src="images/06-report-center.png" alt="报告中心：预览和导出" width="800">

## 项目测试

项目记录了一批 **25 条视频**的测试样本，包含 **20,127 条弹幕**和 **7,276 条评论**。系统标记了其中 670 条文本（2.45%）供复核。这个比例说的是模型在这批样本里标了多少条，不代表实际违规率，也不能用来算准确率。

项目还没有单独标注一批 B 站样本来测模型，也没有做系统压测。下一步可以先抽一批模型容易误判的文本做人工复核，再据此调整阈值。

## 技术实现

前端用 Vue 3、Vite 和 ECharts。后端用 Django，通过 B 站公开接口采集数据，不需要登录 B 站，也不获取私信或其他非公开内容。同一个视频的弹幕、评论和分析结果按 BV 号放在一份 SQLite 缓存里。公开仓库不含原始样本数据库。

<details>
<summary>查看架构图</summary>

<img src="images/07-architecture-diagram.png" alt="项目架构：采集、分析、展示和报告" width="800">

</details>

## 本地配置

安装后端依赖：

```bash
pip install -r requirements.txt
```

参考 `env.example` 设置环境变量，并运行 `python manage.py migrate` 创建空数据库。

前端在 `frontend/` 下：

```bash
npm ci
```

把 `.env.example` 复制为 `.env`，再运行 `npm run build` 生成静态文件。可用 `python manage.py runserver` 启动本地 Django。

未配置百度 NLP 时，情感分析回退到本地朴素贝叶斯 / SnowNLP。OpenAI 审核需要自行配置 API 密钥。本地内容分类使用 [roberta-base-cold](https://huggingface.co/thu-coai/roberta-base-cold)，需按上游说明将模型文件放入 `models/roberta-base-cold/`。

公开版不包含原始数据库、生产配置、构建产物或模型权重；第三方 SDK 和 NLP 库通过依赖安装。此仓库未部署在线服务。
