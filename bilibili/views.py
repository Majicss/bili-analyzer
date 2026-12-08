from django.shortcuts import render
from django.utils import timezone
from biliapi import get_comments, get_danmaku
from django.conf import settings
import requests
import urllib3
from .models import Danmaku
import json
import os
from math import ceil
from datetime import datetime
from io import StringIO
import csv
import re
from django.http.response import JsonResponse, HttpResponse
from pyecharts import options as opts
from pyecharts.charts import Pie, Funnel, Bar, Scatter, Line, WordCloud, Map, Grid
from jieba.analyse import extract_tags
from bilibili import bd_sentiment, sentiment
from collections import Counter
from itertools import groupby

from bilibili.report_export import (
    build_narrative_context,
    html_to_pdf_bytes,
    markdown_to_html_fragment,
    narrative_md_to_pdf_html,
    render_narrative_markdown,
    report_dict_to_pdf_html,
)

import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification


class OpenAIUpstreamHTTPError(Exception):
    """上游 OpenAI 返回非 2xx 时抛出，便于映射为 429/502 等 HTTP 状态。"""

    def __init__(self, status_code, message, retry_after=None):
        super().__init__(message)
        self.status_code = int(status_code)
        self.message = message or f"HTTP {status_code}"
        self.retry_after = retry_after


def _build_openai_moderation_payload(text):
    model = getattr(settings, "OPENAI_MODERATION_MODEL", "omni-moderation-latest") or ""
    # omni 系列官方示例使用结构化 input，避免部分账号/版本下纯字符串被拒
    if "omni" in model.lower():
        return {"model": model, "input": [{"type": "text", "text": text}]}
    return {"model": model, "input": text}


def _call_openai_moderation(text):
    api_key = (getattr(settings, "OPENAI_API_KEY", None) or "").strip()
    if not api_key:
        raise ValueError("未配置 OPENAI_API_KEY")

    base_url = getattr(settings, "OPENAI_BASE_URL", "https://api.openai.com/v1/").rstrip("/")
    url = f"{base_url}/moderations"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = _build_openai_moderation_payload(text)
    proxy = (getattr(settings, "OPENAI_PROXY", None) or "").strip() or (
        os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy") or ""
    ).strip()
    req_kwargs = {
        "headers": headers,
        "json": payload,
        "timeout": 60,
    }
    if proxy:
        req_kwargs["proxies"] = {"http": proxy, "https": proxy}
    verify = bool(getattr(settings, "OPENAI_SSL_VERIFY", True))
    if not verify:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    req_kwargs["verify"] = verify
    try:
        resp = requests.post(url, **req_kwargs)
    except requests.exceptions.SSLError as e:
        raise RuntimeError(
            "连接 OpenAI 时出现 SSL 错误（常见于网络拦截、需代理或证书问题）。"
            "可尝试：1) 系统/终端配置 HTTPS 代理后设置环境变量 OPENAI_PROXY；"
            "2) 将 OPENAI_BASE_URL 改为可访问的兼容网关；"
            "3) 升级 certifi/requests。原始错误：%s" % (e,)
        ) from e
    except requests.exceptions.ProxyError as e:
        used = proxy or "(系统环境 HTTPS_PROXY/HTTP_PROXY)"
        raise RuntimeError(
            "代理不可用：当前使用的代理为「%s」，但本机无法连上（WinError 10061 多为「目标拒绝连接」）。"
            "请检查：1) Clash / v2 等是否已启动；2) 端口是否为 HTTP 代理端口（Clash 常见 7890，非 SOCKS 端口）；"
            "3) 是否开启「Allow LAN / 允许局域网连接」若 Django 跑在别的机器；"
            "4) 若不需要代理，删除环境变量 OPENAI_PROXY、HTTPS_PROXY、HTTP_PROXY 后重启终端与 runserver。"
            " 原始错误：%s" % (used, e,)
        ) from e
    except requests.exceptions.RequestException as e:
        raise RuntimeError("请求 OpenAI 失败：%s" % (e,)) from e
    try:
        data = resp.json()
    except Exception:
        data = {"raw_text": resp.text}

    if resp.status_code >= 400:
        error_msg = None
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                error_msg = err.get("message") or err.get("code")
            elif isinstance(err, str):
                error_msg = err
        retry_after = resp.headers.get("Retry-After")
        raise OpenAIUpstreamHTTPError(
            resp.status_code,
            error_msg or f"OpenAI Moderation 请求失败（HTTP {resp.status_code}）",
            retry_after=retry_after,
        )
    return data


def _format_openai_moderation_result(moderation_data):
    result_item = (moderation_data.get("results") or [{}])[0]
    if not isinstance(result_item, dict):
        result_item = {}
    categories = result_item.get("categories", {}) or {}
    category_scores = result_item.get("category_scores", {}) or {}
    flagged = bool(result_item.get("flagged", False))
    risk_items = []
    for category, score in (category_scores or {}).items():
        try:
            score_f = float(score)
        except (TypeError, ValueError):
            continue
        risk_items.append(
            {
                "category": category,
                "score": round(score_f, 6),
                "flagged": bool(categories.get(category, False)),
            }
        )
    risk_items.sort(key=lambda x: x["score"], reverse=True)
    return {
        "flagged": flagged,
        "categories": categories,
        "category_scores": category_scores,
        "top_risks": risk_items[:5],
        "model": moderation_data.get("model"),
        "id": moderation_data.get("id"),
    }


def moderate_text_openai(request):
    """OpenAI Moderation 代理接口：输入文本，返回审核结果。"""
    try:
        # 不能用「if request.json」判断：空 dict {} 为假，会导致永远读不到 text → 400
        payload = getattr(request, "json", None)
        text = ""
        if isinstance(payload, dict):
            raw = payload.get("text", "")
            text = raw if isinstance(raw, str) else ("" if raw is None else str(raw))
        if not (text or "").strip():
            text = request.GET.get("text", "") or ""

        text = (text or "").strip()
        if not text:
            return JsonResponse({"error": "缺少 text 参数"}, status=400)

        moderation_data = _call_openai_moderation(text)
        formatted = _format_openai_moderation_result(moderation_data)
        return JsonResponse(
            {
                "text": text,
                "moderation": formatted,
            }
        )
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except OpenAIUpstreamHTTPError as e:
        if e.status_code == 429:
            out_status = 429
        elif e.status_code in (401, 403):
            out_status = e.status_code
        elif e.status_code == 503:
            out_status = 503
        else:
            out_status = 502
        body = {
            "error": e.message,
            "upstream_status": e.status_code,
        }
        if e.retry_after:
            body["retry_after"] = str(e.retry_after)
        if e.status_code == 429:
            body["error"] = (
                "OpenAI 接口限流（429）：请等待十余秒后再试，勿连续快速点击「提交检测」。"
                + (f" 上游：{e.message}" if e.message else "")
            )
        return JsonResponse(body, status=out_status)
    except RuntimeError as e:
        return JsonResponse({"error": str(e)}, status=502)
    except Exception as e:
        import traceback
        print(f"OpenAI Moderation 接口异常: {e}")
        print(traceback.format_exc())
        return JsonResponse({"error": f"服务器错误: {str(e)}"}, status=500)

def get_request_bvid(request):
    payload = getattr(request, "json", None)
    body_bvid = payload.get("bvid") if isinstance(payload, dict) else None
    return request.GET.get("bvid") or body_bvid


def load_video_result(bvid, include_comments=False):
    danmaku = Danmaku.objects.filter(bvid=bvid).first()
    changed = False
    if not danmaku:
        result = get_danmaku(bvid)
        if include_comments:
            result.update(get_comments(bvid, aid=result.get("aid")))
        danmaku, created = Danmaku.objects.get_or_create(
            bvid=bvid,
            defaults=dict(bvid=bvid, result=json.dumps(result, ensure_ascii=False)),
        )
    else:
        result = json.loads(danmaku.result)

    if include_comments and "comments" not in result:
        result.update(get_comments(bvid, aid=result.get("aid")))
        changed = True

    result["bvid"] = danmaku.bvid
    if changed:
        danmaku.result = json.dumps(result, ensure_ascii=False)
        danmaku.save(update_fields=["result"])
    return danmaku, result


def get_text_items(result, key):
    return [i for i in result.get(key, []) if i.get("content")]


def build_wordcloud_option(title, items):
    contentset = list(set([i.get("content", "") for i in items if i.get("content")]))
    if not contentset:
        return {
            "title": {"text": title, "left": "center"},
            "series": [{"type": "wordCloud", "data": []}],
        }

    counter = extract_tags(" ".join(contentset), topK=200, withWeight=True)
    data = [{"name": w, "value": float(score)} for w, score in counter]
    return {
        "title": {"text": title, "left": "center"},
        "tooltip": {"show": True},
        "series": [
            {
                "type": "wordCloud",
                "shape": "circle",
                "gridSize": 8,
                "rotationRange": [-90, 90],
                "rotationStep": 45,
                "sizeRange": [14, 90],
                "textStyle": {"color": "#425d5f"},
                "data": data,
            }
        ],
    }


def is_violence_item(item):
    if item.get("violence") == 1:
        return True
    if "violence_prob" in item:
        return item.get("violence_prob", 0) > 0.5
    return False


def detect_items_violence(result, item_key, summary_key, item_label):
    items = result.get(item_key, [])
    text_indexes = [
        (idx, item.get("content", ""))
        for idx, item in enumerate(items)
        if item.get("content")
    ]
    texts = [text for _, text in text_indexes]
    print(f"开始暴力检测，共 {len(texts)} 条{item_label}")

    violence_count = 0
    if texts:
        batch_size = 50
        violence_labels = []
        total_batches = (len(texts) + batch_size - 1) // batch_size
        for i in range(0, len(texts), batch_size):
            batch_num = i // batch_size + 1
            batch = texts[i:i + batch_size]
            print(f"正在检测第 {batch_num}/{total_batches} 批（{len(batch)} 条）...")
            violence_labels.extend(detect_violence(batch, return_probs=True))

        for (idx, _), (label, prob) in zip(text_indexes, violence_labels):
            items[idx]["violence"] = label
            items[idx]["violence_prob"] = round(prob, 4)

        violence_count = sum(1 for label, _ in violence_labels if label == 1)

    for item in items:
        if not item.get("content"):
            item["violence"] = 0
            item["violence_prob"] = 0.0
        elif "violence" not in item:
            item["violence"] = 0
            item["violence_prob"] = 0.0

    total = len(items)
    result[summary_key] = {
        f"total_{item_key}": total,
        f"violence_{item_key}": violence_count,
        "risk_ratio": round((violence_count / total) * 100, 2) if total else 0,
        "updated_at": timezone.now().isoformat(),
    }
    return result


def build_violence_distribution_option(items, item_label):
    prob_bins = [0] * 5
    bin_labels = ["0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8-1.0"]
    scatter_by_bin = [[] for _ in range(5)]

    for idx, item in enumerate(items):
        prob = item.get("violence_prob", 0.0)
        bin_idx = min(int(prob * 5), 4)
        prob_bins[bin_idx] += 1
        scatter_by_bin[bin_idx].append([prob, idx])

    scatter_series = []
    for bin_idx in range(5):
        if scatter_by_bin[bin_idx]:
            scatter_series.append(
                {
                    "type": "scatter",
                    "id": f"bin_{bin_idx}",
                    "dataGroupId": f"bin_{bin_idx}",
                    "data": scatter_by_bin[bin_idx],
                    "symbolSize": 8,
                    "itemStyle": {"opacity": 0.6},
                    "universalTransition": {"enabled": True},
                }
            )

    title = f"{item_label}语言暴力检测概率分布"
    scatter_option = {
        "title": {
            "text": title,
            "subtext": "自动切换：散点图 ↔ 柱状图（每5秒）",
            "left": "center",
        },
        "animationDurationUpdate": 1200,
        "animationEasingUpdate": "cubicOut",
        "tooltip": {
            "trigger": "item",
            "formatter": f"function(params) {{ return '暴力概率: ' + params.value[0].toFixed(4) + '<br/>{item_label}索引: ' + params.value[1]; }}",
        },
        "xAxis": {
            "type": "value",
            "scale": True,
            "name": "暴力概率",
            "nameLocation": "center",
            "nameGap": 30,
            "min": 0,
            "max": 1,
        },
        "yAxis": {
            "type": "value",
            "scale": True,
            "name": f"{item_label}索引",
            "nameLocation": "center",
            "nameGap": 50,
        },
        "visualMap": {
            "type": "continuous",
            "dimension": 0,
            "min": 0,
            "max": 1,
            "inRange": {
                "color": [
                    "#576d6e",
                    "#7E9495",
                    "#a18370",
                    "#c59658",
                    "#d79b55",
                    "#e5a457",
                    "#f0ad59",
                    "#f7b25c",
                    "#ff8a00",
                ]
            },
            "left": "right",
            "top": "center",
        },
        "series": scatter_series,
    }

    bar_option = {
        "title": {
            "text": title,
            "subtext": "自动切换：散点图 ↔ 柱状图（每5秒）",
            "left": "center",
        },
        "animationDurationUpdate": 1200,
        "animationEasingUpdate": "cubicOut",
        "tooltip": {
            "trigger": "axis",
            "formatter": f"function(params) {{ return params[0].name + '<br/>{item_label}数量: ' + params[0].value; }}",
        },
        "xAxis": {
            "type": "category",
            "data": bin_labels,
            "name": "暴力概率区间",
            "nameLocation": "center",
            "nameGap": 30,
            "axisLabel": {"rotate": 45},
        },
        "yAxis": {
            "type": "value",
            "name": f"{item_label}数量",
            "nameLocation": "center",
            "nameGap": 50,
        },
        "series": [
            {
                "type": "bar",
                "id": "total",
                "data": [
                    {"value": prob_bins[idx], "groupId": f"bin_{idx}"}
                    for idx in range(5)
                ],
                "itemStyle": {
                    "color": {
                        "type": "linear",
                        "x": 0,
                        "y": 0,
                        "x2": 0,
                        "y2": 1,
                        "colorStops": [
                            {"offset": 0, "color": "#faa943"},
                            {"offset": 1, "color": "#f08b2a"},
                        ],
                        "global": False,
                    }
                },
                "label": {"show": True, "position": "top"},
                "universalTransition": {
                    "enabled": True,
                    "seriesKey": [f"bin_{i}" for i in range(5)],
                },
            }
        ],
    }

    return {
        "scatterOption": scatter_option,
        "barOption": bar_option,
        "autoSwitch": True,
        "switchInterval": 5000,
    }


def get_video_danmaku(request):
    bvid = get_request_bvid(request)
    if not bvid:
        return JsonResponse({"error": "缺少bvid参数"}, status=400)
    danmaku, result = load_video_result(bvid, include_comments=True)
    return JsonResponse(result)


def duration_format(d, fullduration=None):
    """
    视频时长格式化
    :param d: 时长（秒数）
    :return:
    """
    d = int(float(d))
    result = []
    hour = int(d / (60 * 60))
    result.append("{:0>2}".format(hour))
    dd = int(d % (60 * 60))
    min = int(dd / 60)
    result.append("{:0>2}".format(min))
    sec = int(dd % 60)
    result.append("{:0>2}".format(sec))
    if fullduration and fullduration < 3600:
        return ":".join(result[1:])
    elif d < 3600:
        return ":".join(result[1:])
    return ":".join(result)


def get_danmaku_line(request):
    bvid = request.GET.get("bvid") or request.json.get("bvid")
    danmaku = Danmaku.objects.filter(bvid=bvid).first()
    result = json.loads(danmaku.result)
    durations = dict([[duration_format(i), 0] for i in range(result["duration"] + 1)])
    for i in result["danmaku"]:
        if "progress" in i:
            durations[duration_format(i["progress"] / 1000, result["duration"])] += 1
    durations = list(durations.items())
    durations.sort(key=lambda x: x[0])
    max_ = max(durations, key=lambda x: x[1])[1]
    c = (
        Line()
        .add_xaxis([i[0] for i in durations])
        .add_yaxis(
            "每秒视频弹幕量",
            [i[1] for i in durations],
            is_smooth=True,
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(
                color={
                    "type": "linear",
                    "x": 0,
                    "y": 0,
                    "x2": 0,
                    "y2": 1,
                    "colorStops": [
                        {"offset": 0, "color": "#ff8a00"},
                        {"offset": 0.45, "color": "#faa943"},
                        {"offset": 0.8, "color": "#7E9495"},
                        {"offset": 1, "color": "#5F7677"},
                    ],
                }
            ),
            linestyle_opts=opts.LineStyleOpts(
                width=3,
                color={
                    "type": "linear",
                    "x": 0,
                    "y": 0,
                    "x2": 0,
                    "y2": 1,
                    "colorStops": [
                        {"offset": 0, "color": "#ff8a00"},
                        {"offset": 0.45, "color": "#faa943"},
                        {"offset": 0.8, "color": "#7E9495"},
                        {"offset": 1, "color": "#5F7677"},
                    ],
                },
            ),
        )
        .set_global_opts(
            title_opts=opts.TitleOpts(title="弹幕发送量分析", pos_left="center"),
            legend_opts=opts.LegendOpts(is_show=False),
            xaxis_opts=opts.AxisOpts(
                name="视频进度",
                name_location="center",
                name_gap=40,
                axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="line"),
            ),
            yaxis_opts=opts.AxisOpts(
                name="弹幕量",
                name_location="center",
                name_gap=40,
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
            visualmap_opts=opts.VisualMapOpts(
                range_color=["#5F7677", "#FF8a00"], max_=max_
            ),
        )
    )
    return HttpResponse(c.dump_options(), content_type="application/json")


def get_danmaku_wordcloud(request):
    """
    弹幕词云图分析（直接返回 ECharts5 wordCloud 配置，绕过 pyecharts 兼容问题）
    """
    bvid = request.GET.get("bvid") or request.json.get("bvid")
    danmaku = Danmaku.objects.filter(bvid=bvid).first()
    if not danmaku:
        return JsonResponse({"error": "视频不存在"}, status=404)

    result = json.loads(danmaku.result)

    # 收集弹幕文本
    contentset = list(set([i.get("content", "") for i in result["danmaku"] if i.get("content")]))
    if not contentset:
        # 没有内容时返回一个空词云配置，避免前端报错
        empty_option = {
            "title": {"text": "弹幕词云图分析", "left": "center"},
            "series": [
                {
                    "type": "wordCloud",
                    "data": []
                }
            ]
        }
        return HttpResponse(json.dumps(empty_option, ensure_ascii=False), content_type="application/json")

    # 使用 jieba 提取关键词及权重
    counter = extract_tags(" ".join(contentset), topK=200, withWeight=True)
    # 转成 ECharts wordCloud 需要的 {name, value} 结构
    data = [{"name": w, "value": float(score)} for w, score in counter]

    # 直接构造 ECharts5 的词云配置（配合前端引入的 echarts-wordcloud 插件）
    option = {
        "title": {
            "text": "弹幕词云图分析",
            "left": "center"
        },
        "tooltip": {
            "show": True
        },
        "series": [
            {
                "type": "wordCloud",
                "shape": "circle",
                "gridSize": 8,
                "rotationRange": [-90, 90],
                "rotationStep": 45,
                "sizeRange": [14, 90],
                "textStyle": {
                    "color": "#425d5f"
                },
                "data": data
            }
        ]
    }

    return HttpResponse(json.dumps(option, ensure_ascii=False), content_type="application/json")


def get_danmaku_pie(request):
    bvid = request.GET.get("bvid") or request.json.get("bvid")
    danmaku = Danmaku.objects.filter(bvid=bvid).first()
    result = json.loads(danmaku.result)
    contentset = list(set([i["content"] for i in result["danmaku"]]))
    content = " ".join(contentset)
    pos, neg = bd_sentiment(content[:2000])
    # pos, neg = sentiment(content)
    result = [
        ["负向占比", neg],
        ["正向占比", pos],
    ]
    c = (
        Pie()
        .add(
            "",
            result,
            radius=["50%", "70%"],
            label_opts=opts.LabelOpts(formatter="{b}: {d}%"),
            itemstyle_opts=opts.ItemStyleOpts(
                border_color="#fff",
                border_width=2
            )
        )
        .set_colors(
            [
                "#faa943",  # accent (负向)
                "#425d5f",  # deep (正向)
            ]
        )
        .set_global_opts(
            title_opts=opts.TitleOpts("弹幕情感占比分析", pos_left="center"),
            legend_opts=opts.LegendOpts(
                is_show=True, pos_left="left", pos_top="center", orient="vertical"
            ),
        )
    )
    return HttpResponse(c.dump_options(), content_type="aplication/json")


def get_danmaku_user_bar(request):
    bvid = request.GET.get("bvid") or request.json.get("bvid")
    danmaku = Danmaku.objects.filter(bvid=bvid).first()
    result = json.loads(danmaku.result)
    data = [
        [num, len(list(arr))]
        for num, arr in groupby(
            sorted(list(Counter([i["midHash"] for i in result["danmaku"]]).values()))
        )
    ]
    c = (
        Bar()
        .add_xaxis([i[0] for i in data])
        .add_yaxis(
            "",
            [i[1] for i in data],
            # bar_max_width=40,
            label_opts=opts.LabelOpts(position="top"),
            itemstyle_opts=opts.ItemStyleOpts(
                color={
                    "type": "linear",
                    "x": 0,
                    "y": 0,
                    "x2": 0,
                    "y2": 1,
                    "colorStops": [
                        {"offset": 0, "color": "#f08b2a"},  # accent-dark
                        {"offset": 1, "color": "#bacacb"}    # soft
                    ],
                    "global": False
                }
            ),
        )
        .set_global_opts(
            title_opts=opts.TitleOpts(title="用户弹幕量分布", pos_left="center"),
            legend_opts=opts.LegendOpts(is_show=False),
            xaxis_opts=opts.AxisOpts(
                name="用户发送弹幕量",
                name_location="center",
                name_gap=40,
                axislabel_opts=opts.LabelOpts(),
                axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="shadow"),
            ),
            yaxis_opts=opts.AxisOpts(
                name="弹幕条数",
                name_location="center",
                name_gap=40,
            ),
        )
    )
    return HttpResponse(c.dump_options(), content_type="aplication/json")


def get_comment_line(request):
    bvid = get_request_bvid(request)
    if not bvid:
        return JsonResponse({"error": "缺少bvid参数"}, status=400)
    danmaku, result = load_video_result(bvid, include_comments=True)
    comments = [i for i in result.get("comments", []) if i.get("ctime")]

    buckets = {}
    if comments:
        timestamps = [int(i.get("ctime")) for i in comments]
        span = max(timestamps) - min(timestamps)
        group_by_day = span > 3 * 24 * 60 * 60
        for item in comments:
            dt = datetime.fromtimestamp(int(item.get("ctime")))
            label = dt.strftime("%Y-%m-%d") if group_by_day else dt.strftime("%m-%d %H:00")
            bucket = buckets.setdefault(label, {"sort": dt.timestamp(), "count": 0})
            bucket["sort"] = min(bucket["sort"], dt.timestamp())
            bucket["count"] += 1

    data = sorted(buckets.items(), key=lambda x: x[1]["sort"])
    max_ = max([i[1]["count"] for i in data], default=0)
    c = (
        Line()
        .add_xaxis([i[0] for i in data])
        .add_yaxis(
            "评论数量",
            [i[1]["count"] for i in data],
            is_smooth=True,
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(color="#faa943"),
            linestyle_opts=opts.LineStyleOpts(width=3, color="#faa943"),
        )
        .set_global_opts(
            title_opts=opts.TitleOpts(title="评论发布量分析", pos_left="center"),
            legend_opts=opts.LegendOpts(is_show=False),
            xaxis_opts=opts.AxisOpts(
                name="发布时间",
                name_location="center",
                name_gap=40,
                axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="line"),
            ),
            yaxis_opts=opts.AxisOpts(
                name="评论量",
                name_location="center",
                name_gap=40,
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
            visualmap_opts=opts.VisualMapOpts(
                range_color=["#5F7677", "#FF8a00"], max_=max_ or 1
            ),
        )
    )
    return HttpResponse(c.dump_options(), content_type="application/json")


def get_comment_wordcloud(request):
    bvid = get_request_bvid(request)
    if not bvid:
        return JsonResponse({"error": "缺少bvid参数"}, status=400)
    danmaku, result = load_video_result(bvid, include_comments=True)
    option = build_wordcloud_option("评论词云图分析", get_text_items(result, "comments"))
    return HttpResponse(json.dumps(option, ensure_ascii=False), content_type="application/json")


def get_comment_pie(request):
    bvid = get_request_bvid(request)
    if not bvid:
        return JsonResponse({"error": "缺少bvid参数"}, status=400)
    danmaku, result = load_video_result(bvid, include_comments=True)
    contentset = list(set([i.get("content", "") for i in get_text_items(result, "comments")]))
    content = " ".join(contentset)
    pos, neg = bd_sentiment(content[:2000]) if content else (0, 0)
    c = (
        Pie()
        .add(
            "",
            [["负向占比", neg], ["正向占比", pos]],
            radius=["50%", "70%"],
            label_opts=opts.LabelOpts(formatter="{b}: {d}%"),
            itemstyle_opts=opts.ItemStyleOpts(border_color="#fff", border_width=2),
        )
        .set_colors(["#faa943", "#425d5f"])
        .set_global_opts(
            title_opts=opts.TitleOpts("评论情感占比分析", pos_left="center"),
            legend_opts=opts.LegendOpts(
                is_show=True, pos_left="left", pos_top="center", orient="vertical"
            ),
        )
    )
    return HttpResponse(c.dump_options(), content_type="application/json")


def get_comment_user_bar(request):
    bvid = get_request_bvid(request)
    if not bvid:
        return JsonResponse({"error": "缺少bvid参数"}, status=400)
    danmaku, result = load_video_result(bvid, include_comments=True)
    user_ids = [
        i.get("mid") or i.get("uname")
        for i in result.get("comments", [])
        if i.get("mid") or i.get("uname")
    ]
    data = [
        [num, len(list(arr))]
        for num, arr in groupby(sorted(list(Counter(user_ids).values())))
    ]
    c = (
        Bar()
        .add_xaxis([i[0] for i in data])
        .add_yaxis(
            "",
            [i[1] for i in data],
            label_opts=opts.LabelOpts(position="top"),
            itemstyle_opts=opts.ItemStyleOpts(
                color={
                    "type": "linear",
                    "x": 0,
                    "y": 0,
                    "x2": 0,
                    "y2": 1,
                    "colorStops": [
                        {"offset": 0, "color": "#f08b2a"},
                        {"offset": 1, "color": "#bacacb"},
                    ],
                    "global": False,
                }
            ),
        )
        .set_global_opts(
            title_opts=opts.TitleOpts(title="用户评论量分布", pos_left="center"),
            legend_opts=opts.LegendOpts(is_show=False),
            xaxis_opts=opts.AxisOpts(
                name="用户发表评论量",
                name_location="center",
                name_gap=40,
                axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="shadow"),
            ),
            yaxis_opts=opts.AxisOpts(
                name="用户数量",
                name_location="center",
                name_gap=40,
            ),
        )
    )
    return HttpResponse(c.dump_options(), content_type="application/json")


# 语言暴力检测模型加载（单例模式）
_violence_model = None
_violence_tokenizer = None
_device = None  # 设备（CPU或GPU）

def get_device():
    """检测并返回可用的设备（GPU优先）"""
    global _device
    if _device is None:
        if torch.cuda.is_available():
            _device = torch.device("cuda")
            print(f"使用GPU: {torch.cuda.get_device_name(0)}")
            print(f"GPU内存: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.2f} GB")
        else:
            _device = torch.device("cpu")
            print("使用CPU（未检测到GPU）")
    return _device

def load_violence_model():
    """加载语言暴力检测模型"""
    global _violence_model, _violence_tokenizer
    if _violence_model is None or _violence_tokenizer is None:
        try:
            model_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'models', 'roberta-base-cold')
            model_path = os.path.abspath(model_path)  # 转换为绝对路径
            print(f"Loading model from: {model_path}")
            
            if not os.path.exists(model_path):
                raise FileNotFoundError(f"模型路径不存在: {model_path}")
            
            # 检查必要的文件是否存在
            required_files = ['config.json', 'vocab.txt']
            for file in required_files:
                file_path = os.path.join(model_path, file)
                if not os.path.exists(file_path):
                    raise FileNotFoundError(f"模型文件缺失: {file_path}")
            
            # 检测设备
            device = get_device()
            
            # 使用 AutoTokenizer 和 AutoModel 自动识别模型类型
            print("正在加载 tokenizer...")
            _violence_tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
            print("Tokenizer 加载成功")
            
            print("正在加载模型...")
            _violence_model = AutoModelForSequenceClassification.from_pretrained(
                model_path, 
                local_files_only=True
            )
            # 将模型移到GPU（如果可用）
            _violence_model = _violence_model.to(device)
            _violence_model.eval()
            print(f"模型加载成功，已移至 {device}")
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            print(f"模型加载失败: {e}")
            print(f"详细错误:\n{error_detail}")
            raise
    return _violence_model, _violence_tokenizer


def detect_violence(texts, return_probs=False):
    """检测文本是否为暴力语言
    Args:
        texts: 文本列表
        return_probs: 是否返回概率值，如果为True，返回(预测类别, 暴力概率)的列表
    Returns:
        如果return_probs=False: 预测结果列表，0表示正常，1表示暴力
        如果return_probs=True: [(类别, 暴力概率), ...] 列表，概率范围0-1
    """
    if not texts:
        return []
    
    try:
        model, tokenizer = load_violence_model()
        device = get_device()
        
        # 过滤空文本
        valid_texts = [t if t and t.strip() else "" for t in texts]
        
        if not valid_texts:
            if return_probs:
                return [(0, 0.0)] * len(texts)
            return [0] * len(texts)
        
        # 编码文本
        model_input = tokenizer(
            valid_texts, 
            return_tensors="pt", 
            padding=True, 
            truncation=True, 
            max_length=512
        )
        
        # 将输入数据移到GPU（如果使用GPU）
        model_input = {k: v.to(device) for k, v in model_input.items()}
        
        # 模型推理
        with torch.no_grad():
            outputs = model(**model_input)
            # 处理不同的输出格式
            if isinstance(outputs, tuple):
                logits = outputs[0]
            else:
                logits = outputs.logits
            
            # 将结果移回CPU进行处理
            logits = logits.cpu()
            
            # 使用softmax获取概率
            probs = torch.softmax(logits, dim=-1)
            
            # 获取预测类别和暴力概率（类别1的概率）
            predictions = torch.argmax(logits, dim=-1).tolist()
            violence_probs = probs[:, 1].tolist()  # 获取类别1（暴力）的概率
            
            if return_probs:
                # 返回(类别, 暴力概率)的列表
                return list(zip(predictions, violence_probs))
            else:
                # 只返回类别
                return predictions
                
    except Exception as e:
        # 如果模型加载失败，返回默认值
        import traceback
        error_detail = traceback.format_exc()
        print(f"Violence detection error: {e}")
        print(f"详细错误:\n{error_detail}")
        # 返回默认值（全部标记为正常）
        if return_probs:
            return [(0, 0.0)] * len(texts)
        return [0] * len(texts)


def get_statistics(request):
    """获取统计数据：视频总数、弹幕/评论总数、风险数量、风险比例"""
    try:
        # 1. 视频总数：数据库中存储的视频数量
        video_count = Danmaku.objects.count()
        
        # 2. 统计所有视频的弹幕、评论和风险内容
        total_danmaku = 0
        total_violence_danmaku = 0
        total_comments = 0
        total_violence_comments = 0
        
        all_danmaku_records = Danmaku.objects.all()
        
        for record in all_danmaku_records:
            try:
                result = json.loads(record.result)
                if not isinstance(result, dict):
                    continue

                danmaku_list = result.get("danmaku", [])
                comments = result.get("comments", [])
                summary = result.get("violence_summary")
                comment_summary = result.get("comment_violence_summary")
                
                if isinstance(summary, dict):
                    total_danmaku += summary.get("total_danmaku", len(danmaku_list))
                    total_violence_danmaku += summary.get("violence_danmaku", 0)
                else:
                    total_danmaku += len(danmaku_list)
                    total_violence_danmaku += sum(1 for dm in danmaku_list if is_violence_item(dm))

                if isinstance(comment_summary, dict):
                    total_comments += comment_summary.get("total_comments", len(comments))
                    total_violence_comments += comment_summary.get("violence_comments", 0)
                else:
                    total_comments += len(comments)
                    total_violence_comments += sum(1 for comment in comments if is_violence_item(comment))
            except (json.JSONDecodeError, KeyError) as e:
                print(f"解析视频 {record.bvid} 数据时出错: {e}")
                continue
        
        # 3. 计算风险比例
        total_items = total_danmaku + total_comments
        total_violence_items = total_violence_danmaku + total_violence_comments
        risk_ratio = 0
        if total_items > 0:
            risk_ratio = round((total_violence_items / total_items) * 100, 2)
        
        return JsonResponse({
            "video_count": video_count,
            "total_danmaku": total_danmaku,
            "violence_danmaku": total_violence_danmaku,
            "total_comments": total_comments,
            "violence_comments": total_violence_comments,
            "total_items": total_items,
            "violence_items": total_violence_items,
            "risk_ratio": risk_ratio
        })
        
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"获取统计数据时出错: {e}")
        print(f"详细错误:\n{error_detail}")
        return JsonResponse({
            "error": str(e),
            "video_count": 0,
            "total_danmaku": 0,
            "violence_danmaku": 0,
            "total_comments": 0,
            "violence_comments": 0,
            "total_items": 0,
            "violence_items": 0,
            "risk_ratio": 0
        }, status=500)


def get_detection_records(request):
    """获取所有检测视频的概要信息，用于首页表格展示"""
    try:
        try:
            page = int(request.GET.get("page", 1))
        except (TypeError, ValueError):
            page = 1
        try:
            page_size = int(request.GET.get("page_size", 8))
        except (TypeError, ValueError):
            page_size = 8

        page = page if page > 0 else 1
        page_size = page_size if page_size > 0 else 8

        queryset = Danmaku.objects.all().order_by("-id")
        total = queryset.count()
        total_pages = ceil(total / page_size) if page_size else 1

        start = (page - 1) * page_size
        end = start + page_size
        records = queryset[start:end]
        dataset = []

        for record in records:
            try:
                result = json.loads(record.result)
            except (json.JSONDecodeError, TypeError) as e:
                print(f"解析检测记录 {record.bvid} 失败: {e}")
                continue

            summary = result.get("violence_summary") if isinstance(result, dict) else None
            comment_summary = result.get("comment_violence_summary") if isinstance(result, dict) else None
            danmaku_list = result.get("danmaku", [])
            comments = result.get("comments", [])
            if isinstance(summary, dict):
                total_danmaku = summary.get("total_danmaku", len(danmaku_list))
                violence_danmaku = summary.get("violence_danmaku", 0)
            else:
                total_danmaku = len(danmaku_list)
                violence_danmaku = sum(1 for dm in danmaku_list if is_violence_item(dm))

            if isinstance(comment_summary, dict):
                total_comments = comment_summary.get("total_comments", len(comments))
                violence_comments = comment_summary.get("violence_comments", 0)
            else:
                total_comments = len(comments)
                violence_comments = sum(1 for comment in comments if is_violence_item(comment))

            total_items = total_danmaku + total_comments
            violence_items = violence_danmaku + violence_comments
            risk_ratio = round((violence_items / total_items) * 100, 2) if total_items else 0

            video_name = result.get("title") or result.get("part") or ""
            if not video_name:
                video_name = f"BV号 {record.bvid}"

            dataset.append({
                "id": record.id,
                "video_name": video_name,
                "bvid": record.bvid,
                "data_size": len(record.result.encode("utf-8")) if record.result else 0,
                "total_danmaku": total_danmaku,
                "violence_danmaku": violence_danmaku,
                "total_comments": total_comments,
                "violence_comments": violence_comments,
                "total_items": total_items,
                "violence_items": violence_items,
                "risk_ratio": risk_ratio
            })

        return JsonResponse({
            "records": dataset,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "pages": total_pages if total_pages else 1,
            },
        })
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"获取检测记录时出错: {e}")
        print(f"详细错误:\n{error_detail}")
        return JsonResponse({
            "error": str(e),
            "records": []
        }, status=500)


def get_video_danmaku_with_violence(request):
    """获取视频弹幕并检测语言暴力"""
    try:
        bvid = get_request_bvid(request)
        if not bvid:
            return JsonResponse({"error": "缺少bvid参数"}, status=400)
        
        danmaku = Danmaku.objects.filter(bvid=bvid).first()
        if not danmaku:
            result = get_danmaku(bvid)
            danmaku, created = Danmaku.objects.get_or_create(
                bvid=bvid,
                defaults=dict(bvid=bvid, result=json.dumps(result, ensure_ascii=False)),
            )
        result = json.loads(danmaku.result)
        result["bvid"] = danmaku.bvid
        danmaku_list = result.get("danmaku", [])
        
        # 对弹幕进行暴力检测
        danmaku_texts = [d.get("content", "") for d in danmaku_list if d.get("content")]
        total_texts = len(danmaku_texts)
        print(f"开始暴力检测，共 {total_texts} 条弹幕")
        violence_count = 0
        
        if danmaku_texts:
            try:
                # 批量检测，每批50条（减少批次大小，避免内存问题）
                batch_size = 50
                violence_labels = []
                total_batches = (total_texts + batch_size - 1) // batch_size
                
                for i in range(0, total_texts, batch_size):
                    batch_num = i // batch_size + 1
                    batch = danmaku_texts[i:i+batch_size]
                    print(f"正在检测第 {batch_num}/{total_batches} 批（{len(batch)} 条）...")
                    
                    # 获取预测类别和概率
                    batch_results = detect_violence(batch, return_probs=True)
                    violence_labels.extend(batch_results)
                    print(f"第 {batch_num} 批检测完成")
                
                print(f"所有批次检测完成，共 {len(violence_labels)} 个结果")
                
                # 将检测结果添加到弹幕数据中
                idx = 0
                for d in result["danmaku"]:
                    if d.get("content"):
                        if idx < len(violence_labels):
                            label, prob = violence_labels[idx]
                            d["violence"] = label
                            d["violence_prob"] = round(prob, 4)  # 保留4位小数
                        else:
                            d["violence"] = 0
                            d["violence_prob"] = 0.0
                        idx += 1
                    else:
                        d["violence"] = 0
                        d["violence_prob"] = 0.0
                
                # 统计结果
                violence_count = sum(1 for label, _ in violence_labels if label == 1)
                normal_count = len(violence_labels) - violence_count
                # 计算平均概率
                avg_violence_prob = sum(prob for _, prob in violence_labels) / len(violence_labels) if violence_labels else 0
                high_confidence_violence = sum(1 for label, prob in violence_labels if label == 1 and prob >= 0.8)
                print(f"检测完成：正常 {normal_count} 条，暴力 {violence_count} 条")
                print(f"平均暴力概率: {avg_violence_prob:.4f}")
                print(f"高置信度暴力（概率>=0.8）: {high_confidence_violence} 条")
                
            except Exception as e:
                print(f"暴力检测过程出错: {e}")
                import traceback
                traceback.print_exc()
                # 如果检测失败，给所有弹幕标记为正常
                for d in result["danmaku"]:
                    d["violence"] = 0
                return JsonResponse({
                    "error": f"暴力检测失败: {str(e)}",
                    "bvid": result["bvid"],
                    "danmaku": result["danmaku"]
                }, status=500)
        else:
            print("没有需要检测的弹幕文本")
            # 如果没有文本，给所有弹幕标记为正常
            for d in danmaku_list:
                d["violence"] = 0
                d["violence_prob"] = 0.0
        
        total_danmaku = len(danmaku_list)
        risk_ratio = round((violence_count / total_danmaku) * 100, 2) if total_danmaku else 0
        result["violence_summary"] = {
            "total_danmaku": total_danmaku,
            "violence_danmaku": violence_count,
            "risk_ratio": risk_ratio,
            "updated_at": timezone.now().isoformat(),
        }

        danmaku.result = json.dumps(result, ensure_ascii=False)
        danmaku.save(update_fields=["result"])

        print("准备返回结果...")
        return JsonResponse(result)
    except Exception as e:
        print(f"API错误: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({"error": f"服务器错误: {str(e)}"}, status=500)


def get_video_comments_with_violence(request):
    """获取视频评论并检测语言暴力"""
    try:
        bvid = get_request_bvid(request)
        if not bvid:
            return JsonResponse({"error": "缺少bvid参数"}, status=400)

        danmaku, result = load_video_result(bvid, include_comments=True)
        result = detect_items_violence(
            result,
            item_key="comments",
            summary_key="comment_violence_summary",
            item_label="评论",
        )
        danmaku.result = json.dumps(result, ensure_ascii=False)
        danmaku.save(update_fields=["result"])
        return JsonResponse(result)
    except Exception as e:
        print(f"评论暴力检测API错误: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({"error": f"服务器错误: {str(e)}"}, status=500)


def get_comment_violence_pie(request):
    """获取评论语言暴力检测概率分布"""
    bvid = get_request_bvid(request)
    if not bvid:
        return JsonResponse({"error": "缺少bvid参数"}, status=400)
    danmaku, result = load_video_result(bvid, include_comments=True)
    comments = get_text_items(result, "comments")

    if comments and not any(item.get("violence_prob") is not None for item in comments):
        result = detect_items_violence(
            result,
            item_key="comments",
            summary_key="comment_violence_summary",
            item_label="评论",
        )
        danmaku.result = json.dumps(result, ensure_ascii=False)
        danmaku.save(update_fields=["result"])
        comments = get_text_items(result, "comments")

    return JsonResponse(build_violence_distribution_option(comments, "评论"))


def get_danmaku_violence_pie(request):
    """获取语言暴力检测散点聚合柱状图数据（显示概率分布）"""
    bvid = request.GET.get("bvid") or request.json.get("bvid")
    danmaku = Danmaku.objects.filter(bvid=bvid).first()
    if not danmaku:
        return JsonResponse({"error": "视频不存在"}, status=404)
    
    result = json.loads(danmaku.result)
    
    # 收集所有弹幕的概率数据
    scatter_data = []  # 散点数据：每条弹幕的[概率, 弹幕索引]
    # 将相邻两个 0.1 区间合并为一个，得到 5 段：0-0.2, 0.2-0.4, ...
    prob_bins = [0] * 5  # 柱状图数据：5 个概率区间
    bin_labels = ['0-0.2', '0.2-0.4', '0.4-0.6', '0.6-0.8', '0.8-1.0']
    
    # 获取所有弹幕的概率
    danmaku_list = [d for d in result["danmaku"] if d.get("content")]
    
    # 检查是否有概率数据
    has_prob_data = any(d.get("violence_prob") is not None for d in danmaku_list)
    
    if not has_prob_data:
        # 如果没有概率数据，需要重新检测
        danmaku_texts = [d.get("content", "") for d in danmaku_list]
        if danmaku_texts:
            batch_size = 50
            for i in range(0, len(danmaku_texts), batch_size):
                batch = danmaku_texts[i:i+batch_size]
                batch_results = detect_violence(batch, return_probs=True)
                for idx, (label, prob) in enumerate(batch_results):
                    scatter_data.append([prob, len(scatter_data)])  # [x: 概率, y: 弹幕索引]
                    # 0-1 等分为 5 段，每段宽度 0.2
                    bin_idx = min(int(prob * 5), 4)
                    prob_bins[bin_idx] += 1
    else:
        # 使用已有的概率数据
        for idx, d in enumerate(danmaku_list):
            prob = d.get("violence_prob", 0.0)
            scatter_data.append([prob, idx])  # [x: 概率, y: 弹幕索引]
            bin_idx = min(int(prob * 5), 4)
            prob_bins[bin_idx] += 1
    
    # 创建组合图表：柱状图 + 散点图
    # 使用Grid布局组合两个图表
    
    # 柱状图：显示概率区间分布
    bar = (
        Bar()
        .add_xaxis(bin_labels)
        .add_yaxis(
            "弹幕数量",
            prob_bins,
            label_opts=opts.LabelOpts(is_show=True, position="top"),
            itemstyle_opts=opts.ItemStyleOpts(
                color={
                    "type": "linear",
                    "x": 0,
                    "y": 0,
                    "x2": 0,
                    "y2": 1,
                    "colorStops": [
                        {"offset": 0, "color": "#faa943"},   # accent
                        {"offset": 1, "color": "#f08b2a"}    # accent-dark
                    ],
                    "global": False
                }
            ),
        )
        .set_global_opts(
            xaxis_opts=opts.AxisOpts(
                name="暴力概率区间",
                name_location="center",
                name_gap=30,
                axislabel_opts=opts.LabelOpts(rotate=45)
            ),
            yaxis_opts=opts.AxisOpts(
                name="弹幕数量",
                name_location="center",
                name_gap=50
            ),
            tooltip_opts=opts.TooltipOpts(
                trigger="axis",
                formatter="{b}<br/>弹幕数量: {c}"
            ),
            title_opts=opts.TitleOpts(
                title="语言暴力检测概率分布",
                subtitle="上图：概率区间分布（柱状图），下图：每条弹幕概率分布（散点图）",
                pos_left="center"
            )
        )
    )
    
    # 散点图：显示每条弹幕的具体概率
    scatter = (
        Scatter()
        .add_xaxis([prob for prob, _ in scatter_data])  # X轴：概率值
        .add_yaxis(
            "弹幕分布",
            [[prob, idx] for prob, idx in scatter_data],  # [x, y] 格式
            symbol_size=6,
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(
                opacity=0.5
            )
        )
        .set_global_opts(
            xaxis_opts=opts.AxisOpts(
                name="暴力概率",
                name_location="center",
                name_gap=30,
                min_=0,
                max_=1
            ),
            yaxis_opts=opts.AxisOpts(
                name="弹幕索引",
                name_location="center",
                name_gap=50
            ),
            visualmap_opts=opts.VisualMapOpts(
                type_="continuous",
                dimension=0,
                range_color=[
                    "#576d6e",
                    "#7E9495",
                    "#a18370",
                    "#c59658",
                    "#d79b55",
                    "#e5a457",
                    "#f0ad59",
                    "#f7b25c",
                    "#ff8a00",
                ],
                min_=0,
                max_=1,
                pos_left="right",
                pos_top="center"
            ),
            tooltip_opts=opts.TooltipOpts(
                trigger="item",
                formatter="暴力概率: {c[0]:.4f}<br/>弹幕索引: {c[1]}"
            )
        )
    )
    
    # 构建动态切换的图表配置（返回JSON格式，支持universalTransition）
    # 按概率区间分组散点数据，用于动态聚合（5 段）
    scatter_by_bin = [[] for _ in range(5)]
    for prob, idx in scatter_data:
        bin_idx = min(int(prob * 5), 4)
        scatter_by_bin[bin_idx].append([prob, idx])
    
    # 散点图配置（初始视图）
    scatter_series = []
    for bin_idx in range(5):
        if scatter_by_bin[bin_idx]:
            scatter_series.append({
                "type": "scatter",
                "id": f"bin_{bin_idx}",
                "dataGroupId": f"bin_{bin_idx}",
                "data": scatter_by_bin[bin_idx],
                "symbolSize": 8,
                "itemStyle": {
                    "opacity": 0.6
                },
                # 注意：delay 只能是函数或数字，不能用字符串形式的函数。
                # 这里仅启用 universalTransition，具体随机延迟交给前端或统一动画控制。
                "universalTransition": {
                    "enabled": True
                }
            })
    
    scatter_option = {
        "title": {
        "text": "语言暴力检测概率分布",
        "subtext": "自动切换：散点图 ↔ 柱状图（每5秒）",
        "left": "center"
        },
        # 拉长更新动画时长，让散点↔柱状过渡更慢
        "animationDurationUpdate": 1200,
        "animationEasingUpdate": "cubicOut",
        "tooltip": {
            "trigger": "item",
            "formatter": "function(params) { return '暴力概率: ' + params.value[0].toFixed(4) + '<br/>弹幕索引: ' + params.value[1]; }"
        },
        "xAxis": {
            "type": "value",
            "scale": True,
            "name": "暴力概率",
            "nameLocation": "center",
            "nameGap": 30,
            "min": 0,
            "max": 1
        },
        "yAxis": {
            "type": "value",
            "scale": True,
            "name": "弹幕索引",
            "nameLocation": "center",
            "nameGap": 50
        },
        "visualMap": {
            "type": "continuous",
            "dimension": 0,
            "min": 0,
            "max": 1,
            "inRange": {
                "color": [
                    "#576d6e",
                    "#7E9495",
                    "#a18370",
                    "#c59658",
                    "#d79b55",
                    "#e5a457",
                    "#f0ad59",
                    "#f7b25c",
                    "#ff8a00",
                ]
            },
            "left": "right",
            "top": "center"
        },
        "series": scatter_series
    }
    
    # 柱状图配置（聚合视图）
    bar_data = []
    for bin_idx in range(5):
        bar_data.append({
            "value": prob_bins[bin_idx],
            "groupId": f"bin_{bin_idx}"
        })
    
    bar_option = {
        "title": {
            "text": "语言暴力检测概率分布",
            "subtext": "自动切换：散点图 ↔ 柱状图（每3秒）",
            "left": "center"
        },
        # 与散点图保持一致的较慢过渡效果
        "animationDurationUpdate": 1200,
        "animationEasingUpdate": "cubicOut",
        "tooltip": {
            "trigger": "axis",
            "formatter": "function(params) { return params[0].name + '<br/>弹幕数量: ' + params[0].value; }"
        },
        "xAxis": {
            "type": "category",
            "data": bin_labels,
            "name": "暴力概率区间",
            "nameLocation": "center",
            "nameGap": 30,
            "axisLabel": {
                "rotate": 45
            }
        },
        "yAxis": {
            "type": "value",
            "name": "弹幕数量",
            "nameLocation": "center",
            "nameGap": 50
        },
        "series": [{
            "type": "bar",
            "id": "total",
            "data": bar_data,
            "itemStyle": {
                "color": {
                    "type": "linear",
                    "x": 0,
                    "y": 0,
                    "x2": 0,
                    "y2": 1,
                    "colorStops": [
                        {"offset": 0, "color": "#faa943"},   # accent
                        {"offset": 1, "color": "#f08b2a"}    # accent-dark
                    ],
                    "global": False
                }
            },
            "label": {
                "show": True,
                "position": "top"
            },
            "universalTransition": {
                "enabled": True,
                "seriesKey": [f"bin_{i}" for i in range(5)]
            }
        }]
    }
    
    # 返回包含两个配置的对象
    result_data = {
        "scatterOption": scatter_option,
        "barOption": bar_option,
        "autoSwitch": True,
        "switchInterval": 5000
    }
    
    return JsonResponse(result_data)


def get_danmaku_violence_bar(request):
    """获取语言暴力检测柱状图数据（按时间分布）"""
    bvid = request.GET.get("bvid") or request.json.get("bvid")
    danmaku = Danmaku.objects.filter(bvid=bvid).first()
    if not danmaku:
        return JsonResponse({"error": "视频不存在"}, status=404)
    
    result = json.loads(danmaku.result)
    
    # 按时间段统计暴力和正常弹幕
    durations = dict([[duration_format(i), {"normal": 0, "violence": 0}] for i in range(result["duration"] + 1)])
    
    # 获取所有弹幕内容
    danmaku_list = [d for d in result["danmaku"] if d.get("progress") and d.get("content")]
    danmaku_texts = [d.get("content", "") for d in danmaku_list]
    
    if danmaku_texts:
        # 批量检测
        batch_size = 100
        violence_labels = []
        for i in range(0, len(danmaku_texts), batch_size):
            batch = danmaku_texts[i:i+batch_size]
            batch_labels = detect_violence(batch)
            violence_labels.extend(batch_labels)
        
        # 按时间段统计
        for idx, d in enumerate(danmaku_list):
            if idx < len(violence_labels):
                time_key = duration_format(d["progress"] / 1000, result["duration"])
                if time_key in durations:
                    if violence_labels[idx] == 1:
                        durations[time_key]["violence"] += 1
                    else:
                        durations[time_key]["normal"] += 1
    
    time_keys = sorted(durations.keys())
    normal_data = [durations[k]["normal"] for k in time_keys]
    violence_data = [durations[k]["violence"] for k in time_keys]
    
    c = (
        Bar()
        .add_xaxis(time_keys)
        .add_yaxis(
            "正常弹幕",
            normal_data,
            stack="弹幕",
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(
                color={
                    "type": "linear",
                    "x": 0,
                    "y": 0,
                    "x2": 0,
                    "y2": 1,
                    "colorStops": [
                        {"offset": 0, "color": "#bacacb"},  # soft
                        {"offset": 1, "color": "#425d5f"}   # deep
                    ],
                    "global": False
                }
            ),
        )
        .add_yaxis(
            "暴力弹幕",
            violence_data,
            stack="弹幕",
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(
                color={
                    "type": "linear",
                    "x": 0,
                    "y": 0,
                    "x2": 0,
                    "y2": 1,
                    "colorStops": [
                        {"offset": 0, "color": "#faa943"},  # accent
                        {"offset": 1, "color": "#f08b2a"}   # accent-dark
                    ],
                    "global": False
                }
            ),
        )
        .set_global_opts(
            title_opts=opts.TitleOpts(title="语言暴力检测时间分布", pos_left="center"),
            legend_opts=opts.LegendOpts(is_show=True),
            xaxis_opts=opts.AxisOpts(
                name="视频进度",
                name_location="center",
                name_gap=40,
                axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="line"),
            ),
            yaxis_opts=opts.AxisOpts(
                name="弹幕量",
                name_location="center",
                name_gap=40,
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
        )
    )
    return HttpResponse(c.dump_options(), content_type="application/json")


def _danmaku_time_segments(danmaku_list, duration_sec):
    """按视频进度将弹幕分为 10 段，便于报告展示。"""
    n = 10
    try:
        duration_sec = int(float(duration_sec or 0))
    except (TypeError, ValueError):
        duration_sec = 0
    counts = [0] * n
    labels = []
    for i in range(n):
        if duration_sec > 0:
            start = int(duration_sec * i / n)
            end = int(duration_sec * (i + 1) / n)
            labels.append(f"{start}s–{end}s")
        else:
            labels.append(f"第{i + 1}段")
    for d in danmaku_list or []:
        p = d.get("progress")
        if p is None:
            continue
        try:
            sec = float(p) / 1000.0
        except (TypeError, ValueError):
            continue
        if duration_sec > 0:
            idx = min(n - 1, int(sec / duration_sec * n))
        else:
            idx = 0
        counts[idx] += 1
    return [{"segment": labels[i], "count": counts[i]} for i in range(n)]


def _top_keywords_for_items(items, top_k=30):
    texts = [i.get("content", "").strip() for i in (items or []) if i.get("content")]
    if not texts:
        return []
    try:
        joined = " ".join(set(texts))
        counter = extract_tags(joined, topK=top_k, withWeight=True)
        return [{"word": w, "weight": round(float(s), 4)} for w, s in counter]
    except Exception:
        return []


def _safe_bd_sentiment(text):
    if not (text or "").strip():
        return None
    try:
        sample = text[:8000]
        pos, neg = bd_sentiment(sample[:2000])
        return {"positive": round(float(pos), 4), "negative": round(float(neg), 4)}
    except Exception:
        return None


def _violence_block_from_result(result, danmaku_list, comments_list):
    summary = result.get("violence_summary") if isinstance(result, dict) else None
    csummary = result.get("comment_violence_summary") if isinstance(result, dict) else None
    if isinstance(summary, dict):
        total_dm = summary.get("total_danmaku", len(danmaku_list))
        v_dm = summary.get("violence_danmaku", 0)
    else:
        total_dm = len(danmaku_list)
        v_dm = sum(1 for dm in danmaku_list if is_violence_item(dm))
    if isinstance(csummary, dict):
        total_c = csummary.get("total_comments", len(comments_list))
        v_c = csummary.get("violence_comments", 0)
    else:
        total_c = len(comments_list)
        v_c = sum(1 for c in comments_list if is_violence_item(c))
    total_items = total_dm + total_c
    v_items = v_dm + v_c
    risk_pct = round((v_items / total_items) * 100, 2) if total_items else 0.0
    return {
        "danmaku_total": total_dm,
        "danmaku_violence": v_dm,
        "comments_total": total_c,
        "comments_violence": v_c,
        "items_total": total_items,
        "violence_items": v_items,
        "risk_percent": risk_pct,
    }


def _risk_samples(danmaku_list, comments_list, limit=10):
    out = []
    for d in danmaku_list or []:
        if is_violence_item(d) and d.get("content"):
            out.append({"source": "danmaku", "content": (d.get("content") or "")[:120]})
            if len(out) >= limit:
                return out
    for c in comments_list or []:
        if is_violence_item(c) and c.get("content"):
            out.append({"source": "comment", "content": (c.get("content") or "")[:120]})
            if len(out) >= limit:
                break
    return out


def _top_comments_by_like(comments_list, n=8):
    items = [c for c in (comments_list or []) if c.get("content")]
    items.sort(key=lambda x: int(x.get("like") or 0), reverse=True)
    return [
        {
            "content": (c.get("content") or "")[:200],
            "like": int(c.get("like") or 0),
            "source": c.get("source") or "",
        }
        for c in items[:n]
    ]


def build_bullet_comment_report_dict(result, bvid):
    """聚合弹幕与评论分析指标（供接口与导出共用）。"""
    if not isinstance(result, dict):
        result = {}
    danmaku_list = result.get("danmaku") or []
    comments_list = result.get("comments") or []
    duration_sec = result.get("duration")
    title = result.get("title") or result.get("part") or ""
    owner = (result.get("owner") or {}) if isinstance(result.get("owner"), dict) else {}
    owner_name = owner.get("name") or ""

    dm_contents = " ".join([d.get("content", "") for d in danmaku_list if d.get("content")])
    c_contents = " ".join([c.get("content", "") for c in comments_list if c.get("content")])

    violence = _violence_block_from_result(result, danmaku_list, comments_list)
    segments = _danmaku_time_segments(danmaku_list, duration_sec)

    unique_dm_hash = len({d.get("midHash") for d in danmaku_list if d.get("midHash")})

    likes = [int(c.get("like") or 0) for c in comments_list]
    avg_like = round(sum(likes) / len(likes), 2) if likes else 0

    insights = []
    if violence["items_total"]:
        insights.append(
            f"本视频共抓取互动文本 {violence['items_total']} 条（弹幕 {violence['danmaku_total']}、评论 {violence['comments_total']}），"
            f"其中模型判定高风险 {violence['violence_items']} 条，约占 {violence['risk_percent']}%。"
        )
    else:
        insights.append("当前视频暂无弹幕或评论样本，建议确认链接或稍后重试抓取。")
    if violence["danmaku_total"] and segments and max(s["count"] for s in segments) > 0:
        peak = max(segments, key=lambda x: x["count"])
        insights.append(f"弹幕在时间轴上于「{peak['segment']}」相对集中（{peak['count']} 条）。")
    if comments_list:
        insights.append(
            f"评论样本共 {len(comments_list)} 条，平台展示总评论约 {result.get('comment_total', '—')} 条。"
        )

    sent_dm = _safe_bd_sentiment(dm_contents)
    sent_c = _safe_bd_sentiment(c_contents)

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "bvid": bvid or result.get("bvid") or "",
        "video": {
            "title": title,
            "bvid": bvid or result.get("bvid") or "",
            "owner_name": owner_name,
            "duration_seconds": duration_sec,
            "duration_label": duration_format(int(float(duration_sec or 0))) if duration_sec is not None else "",
            "aid": result.get("aid"),
        },
        "danmaku": {
            "count": len(danmaku_list),
            "unique_sender_hash_count": unique_dm_hash,
            "time_segments": segments,
            "top_keywords": _top_keywords_for_items(danmaku_list),
            "sentiment": sent_dm,
        },
        "comments": {
            "fetched_count": len(comments_list),
            "platform_total": result.get("comment_total"),
            "avg_like": avg_like,
            "top_keywords": _top_keywords_for_items(comments_list),
            "sentiment": sent_c,
            "top_by_like": _top_comments_by_like(comments_list),
        },
        "violence_overview": violence,
        "risk_content_samples": _risk_samples(danmaku_list, comments_list),
        "insights": insights,
    }


def _report_to_markdown(report):
    lines = [
        "# 弹幕与评论分析报告",
        "",
        f"- 生成时间：{report.get('generated_at', '')}",
        f"- BV 号：`{report.get('bvid', '')}`",
        "",
        "## 视频信息",
        "",
    ]
    v = report.get("video") or {}
    lines.extend(
        [
            f"- 标题：{v.get('title') or '—'}",
            f"- UP 主：{v.get('owner_name') or '—'}",
            f"- 时长：{v.get('duration_label') or str(v.get('duration_seconds') or '—')}",
            "",
            "## 弹幕概览",
            "",
        ]
    )
    d = report.get("danmaku") or {}
    lines.append(f"- 弹幕条数：{d.get('count', 0)}")
    lines.append(f"- 去重发送端哈希数（近似独立发送者规模）：{d.get('unique_sender_hash_count', 0)}")
    if d.get("sentiment"):
        s = d["sentiment"]
        lines.append(f"- 情感倾向（百度接口，基于文本抽样）：正向 {s.get('positive')}，负向 {s.get('negative')}")
    lines.append("")
    lines.append("### 关键词 Top")
    for kw in (d.get("top_keywords") or [])[:20]:
        lines.append(f"- {kw.get('word')}（权重 {kw.get('weight')}）")
    lines.append("")
    lines.append("### 弹幕时间分布（按视频进度分段）")
    for seg in d.get("time_segments") or []:
        lines.append(f"- {seg.get('segment')}：{seg.get('count')} 条")
    lines.append("")
    lines.append("## 评论概览")
    c = report.get("comments") or {}
    lines.append(f"- 本次抓取条数：{c.get('fetched_count', 0)}")
    lines.append(f"- 平台评论总数（接口返回）：{c.get('platform_total', '—')}")
    lines.append(f"- 平均点赞：{c.get('avg_like', 0)}")
    if c.get("sentiment"):
        s = c["sentiment"]
        lines.append(f"- 情感倾向（抽样）：正向 {s.get('positive')}，负向 {s.get('negative')}")
    lines.append("")
    lines.append("### 评论关键词 Top")
    for kw in (c.get("top_keywords") or [])[:20]:
        lines.append(f"- {kw.get('word')}（权重 {kw.get('weight')}）")
    lines.append("")
    lines.append("### 高赞评论摘录")
    for row in c.get("top_by_like") or []:
        lines.append(f"- [{row.get('like')} 赞] {row.get('content', '')[:160]}")
    lines.append("")
    lines.append("## 语言暴力 / 风险概览")
    vo = report.get("violence_overview") or {}
    lines.extend(
        [
            f"- 弹幕总数 / 风险数：{vo.get('danmaku_total')} / {vo.get('danmaku_violence')}",
            f"- 评论总数 / 风险数：{vo.get('comments_total')} / {vo.get('comments_violence')}",
            f"- 合计风险占比：{vo.get('risk_percent')}%",
            "",
            "## 结论摘要",
            "",
        ]
    )
    for t in report.get("insights") or []:
        lines.append(f"- {t}")
    lines.append("")
    lines.append("## 风险文本样例（截断展示）")
    for s in report.get("risk_content_samples") or []:
        src = "弹幕" if s.get("source") == "danmaku" else "评论"
        lines.append(f"- [{src}] `{s.get('content', '')}`")
    lines.append("")
    return "\n".join(lines)


def _report_to_csv(report):
    buf = StringIO()
    w = csv.writer(buf)
    w.writerow(["section", "key", "value"])
    w.writerow(["meta", "generated_at", report.get("generated_at", "")])
    w.writerow(["meta", "bvid", report.get("bvid", "")])
    v = report.get("video") or {}
    for k, val in v.items():
        w.writerow(["video", k, val])
    d = report.get("danmaku") or {}
    w.writerow(["danmaku", "count", d.get("count", "")])
    w.writerow(["danmaku", "unique_sender_hash_count", d.get("unique_sender_hash_count", "")])
    if d.get("sentiment"):
        w.writerow(["danmaku_sentiment", "positive", d["sentiment"].get("positive")])
        w.writerow(["danmaku_sentiment", "negative", d["sentiment"].get("negative")])
    for kw in (d.get("top_keywords") or [])[:50]:
        w.writerow(["danmaku_keyword", kw.get("word"), kw.get("weight")])
    for seg in d.get("time_segments") or []:
        w.writerow(["danmaku_segment", seg.get("segment"), seg.get("count")])
    c = report.get("comments") or {}
    w.writerow(["comments", "fetched_count", c.get("fetched_count", "")])
    w.writerow(["comments", "platform_total", c.get("platform_total", "")])
    w.writerow(["comments", "avg_like", c.get("avg_like", "")])
    if c.get("sentiment"):
        w.writerow(["comment_sentiment", "positive", c["sentiment"].get("positive")])
        w.writerow(["comment_sentiment", "negative", c["sentiment"].get("negative")])
    for kw in (c.get("top_keywords") or [])[:50]:
        w.writerow(["comment_keyword", kw.get("word"), kw.get("weight")])
    vo = report.get("violence_overview") or {}
    for k, val in vo.items():
        w.writerow(["violence", k, val])
    return "\ufeff" + buf.getvalue()


def get_bullet_comment_report(request):
    """返回单视频的弹幕与评论分析报告（JSON）。"""
    try:
        bvid = get_request_bvid(request)
        if not bvid:
            return JsonResponse({"error": "缺少 bvid 参数"}, status=400)
        _, result = load_video_result(bvid, include_comments=True)
        report = build_bullet_comment_report_dict(result, bvid)
        return JsonResponse(report, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)


def export_bullet_comment_report(request):
    """导出分析报告：format=markdown | json | pdf"""
    try:
        bvid = request.GET.get("bvid") or ""
        fmt = (request.GET.get("format") or "markdown").lower()
        if not bvid:
            return JsonResponse({"error": "缺少 bvid 参数"}, status=400)
        if fmt not in ("markdown", "json", "pdf"):
            return JsonResponse({"error": "format 仅支持 markdown、json、pdf"}, status=400)
        _, result = load_video_result(bvid, include_comments=True)
        report = build_bullet_comment_report_dict(result, bvid)
        safe_bvid = re.sub(r"[^\w\-]+", "_", bvid)[:40]
        if fmt == "json":
            body = json.dumps(report, ensure_ascii=False, indent=2)
            resp = HttpResponse(body, content_type="application/json; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="bullet_comment_report_{safe_bvid}.json"'
            return resp
        if fmt == "markdown":
            md = _report_to_markdown(report)
            resp = HttpResponse(md, content_type="text/markdown; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="bullet_comment_report_{safe_bvid}.md"'
            return resp
        pdf_html = report_dict_to_pdf_html(report)
        pdf_bytes = html_to_pdf_bytes(pdf_html, plain_text_fallback=_report_to_markdown(report))
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="bullet_comment_report_{safe_bvid}.pdf"'
        return resp
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)


def get_narrative_bullet_report(request):
    """Jinja2 模板叙事报告（JSON：含 markdown、html 片段、meta 变量）。"""
    try:
        bvid = get_request_bvid(request)
        if not bvid:
            return JsonResponse({"error": "缺少 bvid 参数"}, status=400)
        _, result = load_video_result(bvid, include_comments=True)
        report = build_bullet_comment_report_dict(result, bvid)
        meta = build_narrative_context(report, result)
        md = render_narrative_markdown(meta)
        html = markdown_to_html_fragment(md)
        return JsonResponse(
            {"bvid": bvid, "markdown": md, "html": html, "meta": meta},
            json_dumps_params={"ensure_ascii": False},
        )
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)


def _build_combined_markdown(report: dict, narrative_md: str, meta: dict) -> str:
    """把叙事报告 + 弹幕评论聚合报告合并为一个 Markdown。"""
    title = (meta.get("video_title") or report.get("video", {}).get("title") or "弹幕与评论综合分析报告").strip()
    parts: list = [
        f"# {title} · 综合分析报告",
        "",
        f"- 生成时间：{report.get('generated_at', '')}",
        f"- BV 号：`{report.get('bvid', '')}`",
        "",
        "## 一、叙事分析",
        "",
    ]
    body = (narrative_md or "").strip()
    # 叙事 Markdown 自带一级标题，去掉以避免与综合标题撞层级
    body = re.sub(r"^\s*#\s+.+\n+", "", body, count=1)
    parts.append(body)
    parts.extend([
        "",
        "---",
        "",
        "## 二、弹幕与评论聚合数据",
        "",
    ])
    aggregate = _report_to_markdown(report).strip()
    aggregate = re.sub(r"^\s*#\s+.+\n+", "", aggregate, count=1)
    parts.append(aggregate)
    return "\n".join(parts)


def get_combined_report(request):
    """合并：叙事报告（含 html/meta） + 弹幕评论聚合（同 get_bullet_comment_report）。"""
    try:
        bvid = get_request_bvid(request)
        if not bvid:
            return JsonResponse({"error": "缺少 bvid 参数"}, status=400)
        _, result = load_video_result(bvid, include_comments=True)
        report = build_bullet_comment_report_dict(result, bvid)
        meta = build_narrative_context(report, result)
        narrative_md = render_narrative_markdown(meta)
        narrative_html = markdown_to_html_fragment(narrative_md)
        combined_md = _build_combined_markdown(report, narrative_md, meta)
        return JsonResponse(
            {
                "bvid": bvid,
                "report": report,
                "narrative": {"markdown": narrative_md, "html": narrative_html, "meta": meta},
                "combined_markdown": combined_md,
            },
            json_dumps_params={"ensure_ascii": False},
        )
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)


def export_combined_report(request):
    """导出合并报告：format=markdown | json | pdf"""
    try:
        bvid = request.GET.get("bvid") or ""
        fmt = (request.GET.get("format") or "markdown").lower()
        if not bvid:
            return JsonResponse({"error": "缺少 bvid 参数"}, status=400)
        if fmt not in ("markdown", "json", "pdf"):
            return JsonResponse({"error": "format 仅支持 markdown、json、pdf"}, status=400)
        _, result = load_video_result(bvid, include_comments=True)
        report = build_bullet_comment_report_dict(result, bvid)
        meta = build_narrative_context(report, result)
        narrative_md = render_narrative_markdown(meta)
        combined_md = _build_combined_markdown(report, narrative_md, meta)
        safe_bvid = re.sub(r"[^\w\-]+", "_", bvid)[:40]
        title = (meta.get("video_title") or report.get("video", {}).get("title") or "综合分析报告")[:80]
        if fmt == "json":
            body = json.dumps(
                {"bvid": bvid, "report": report, "narrative": {"markdown": narrative_md, "meta": meta},
                 "combined_markdown": combined_md},
                ensure_ascii=False,
                indent=2,
            )
            resp = HttpResponse(body, content_type="application/json; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="combined_report_{safe_bvid}.json"'
            return resp
        if fmt == "markdown":
            resp = HttpResponse(combined_md, content_type="text/markdown; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="combined_report_{safe_bvid}.md"'
            return resp
        pdf_bytes = html_to_pdf_bytes("", plain_text_fallback=combined_md)
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="combined_report_{safe_bvid}.pdf"'
        return resp
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)


def export_narrative_bullet_report(request):
    """导出模板叙事报告：format=markdown | json | pdf"""
    try:
        bvid = request.GET.get("bvid") or ""
        fmt = (request.GET.get("format") or "markdown").lower()
        if not bvid:
            return JsonResponse({"error": "缺少 bvid 参数"}, status=400)
        if fmt not in ("markdown", "json", "pdf"):
            return JsonResponse({"error": "format 仅支持 markdown、json、pdf"}, status=400)
        _, result = load_video_result(bvid, include_comments=True)
        report = build_bullet_comment_report_dict(result, bvid)
        meta = build_narrative_context(report, result)
        md = render_narrative_markdown(meta)
        safe_bvid = re.sub(r"[^\w\-]+", "_", bvid)[:40]
        title = (meta.get("video_title") or "叙事报告")[:60]
        if fmt == "json":
            body = json.dumps(
                {"bvid": bvid, "markdown": md, "meta": meta},
                ensure_ascii=False,
                indent=2,
            )
            resp = HttpResponse(body, content_type="application/json; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="narrative_report_{safe_bvid}.json"'
            return resp
        if fmt == "markdown":
            resp = HttpResponse(md, content_type="text/markdown; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="narrative_report_{safe_bvid}.md"'
            return resp
        pdf_html = narrative_md_to_pdf_html(md, title=title)
        pdf_bytes = html_to_pdf_bytes(pdf_html, plain_text_fallback=md)
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="narrative_report_{safe_bvid}.pdf"'
        return resp
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)
