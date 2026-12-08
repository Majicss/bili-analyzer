# Bili Analyzer｜B 站弹幕与评论分析

**同一支视频，弹幕在看哪一刻，评论又在讨论什么？**

Bili Analyzer 把视频里的即时弹幕和评论区的讨论放在一起看。输入视频链接后，可以从时间曲线找到讨论高峰，再用词云和情感分布看大家在聊什么，也能把分析结果整理成报告。


## 答辩与演示视频

从一条 B 站视频链接，到弹幕趋势、评论情感和可导出的分析报告。全片 8 分 49 秒。

[▶ 观看完整视频](docs/defense-demo.md)

## 项目包含什么

- **弹幕与评论对照**：时间趋势、词云和情感分布。
- **内容风险辅助分析**：可配置文本审核服务或本地中文分类模型，结果不替代人工判断。
- **报告导出**：支持弹幕报告、叙事报告和弹幕评论联合报告。

前端使用 Vue 3、Vite 和 ECharts，后端使用 Django。

## 本地配置

安装后端依赖：pip install -r requirements.txt。参考 env.example 设置环境变量，并运行 python manage.py migrate 创建空数据库。前端在 frontend/ 下用 npm ci 安装依赖，把 .env.example 复制为 .env，再运行 npm run build 生成静态文件。可用 python manage.py runserver 启动本地 Django。

未配置百度 NLP 时，情感分析回退到本地 SnowNLP。OpenAI 审核需要自行配置 API 密钥。本地内容分类使用 [roberta-base-cold](https://huggingface.co/thu-coai/roberta-base-cold)，需按上游说明将模型文件放入 models/roberta-base-cold/。

公开版不包含原始数据库、生产配置、构建产物或模型权重；第三方 SDK 和 NLP 库通过依赖安装。此仓库未部署在线服务。
