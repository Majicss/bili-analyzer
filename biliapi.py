import requests
import google.protobuf.text_format as text_format
import dm_pb2 as Danmaku
from pprint import pprint

url = "https://api.bilibili.com/x/v2/dm/web/seg.so"


{
    "code": 0,
    "message": "0",
    "ttl": 1,
    "data": [
        {
            "cid": 1088197321,
            "page": 1,
            "from": "vupload",
            "part": "硕士、博士是不是只要会应用神经网络就可以了啊！学了半天还是搞不懂！-人工智能/深度学习/机器学习/计算机视觉",
            "duration": 139,
            "vid": "",
            "weblink": "",
            "dimension": {"width": 2560, "height": 1440, "rotate": 0},
            "first_frame": "http://i2.hdslb.com/bfs/storyff/n230408qn9dzqe26ao9dh2l175lrdbkl_firsti.jpg",
        }
    ],
}

{
    "color": 16777215,
    "content": "听一个数学系老师说有些数学方法数学系还没研究明白工科就已经拿了应用了",
    "ctime": 1681121058,
    "fontsize": 25,
    "id": 1292096102337925888,
    "idStr": "1292096102337925888",
    "midHash": "72ba8508",
    "mode": 1,
    "progress": 20778,
    "weight": 11,
}

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com",
    "Origin": "https://www.bilibili.com",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def _get_json(api_url, params=None):
    resp = requests.get(api_url, params=params, headers=headers, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 0:
        raise ValueError(f"Bilibili API error: {data.get('code')} {data.get('message')}")
    return data.get("data") or {}


def get_video_view(bvid):
    return _get_json(
        "https://api.bilibili.com/x/web-interface/view",
        params={"bvid": bvid},
    )


def _first_page_info(view):
    pages = view.get("pages") or [{}]
    result = dict(pages[0])
    result.update(
        {
            "aid": view.get("aid"),
            "bvid": view.get("bvid"),
            "title": view.get("title"),
            "pic": view.get("pic"),
            "pubdate": view.get("pubdate"),
            "ctime": view.get("ctime"),
            "desc": view.get("desc"),
            "owner": view.get("owner"),
            "stat": view.get("stat"),
        }
    )
    result["cid"] = result.get("cid") or view.get("cid")
    result["duration"] = result.get("duration") or view.get("duration") or 0
    result["part"] = result.get("part") or view.get("title") or ""
    return result


def _normalize_comment(reply, source="comment"):
    member = reply.get("member") or {}
    content = reply.get("content") or {}
    rpid = reply.get("rpid") or reply.get("rpid_str")
    return {
        "id": str(rpid or ""),
        "rpid": rpid,
        "root": reply.get("root", 0),
        "parent": reply.get("parent", 0),
        "mid": str(member.get("mid") or reply.get("mid") or ""),
        "uname": member.get("uname", ""),
        "content": content.get("message", ""),
        "ctime": reply.get("ctime", 0),
        "like": reply.get("like", 0),
        "reply_count": reply.get("count", 0) or reply.get("rcount", 0),
        "source": source,
    }


def get_comments(bvid, aid=None, max_pages=30, page_size=30):
    if aid is None:
        aid = get_video_view(bvid).get("aid")
    if not aid:
        return {
            "comment_total": 0,
            "comment_fetched": 0,
            "comments": [],
        }

    comments = []
    seen = set()
    next_cursor = 0
    total = 0

    for _ in range(max_pages):
        data = _get_json(
            "https://api.bilibili.com/x/v2/reply/main",
            params={
                "type": 1,
                "oid": aid,
                "mode": 2,
                "next": next_cursor,
                "ps": page_size,
            },
        )
        cursor = data.get("cursor") or {}
        total = cursor.get("all_count") or total

        def append_reply(reply, source):
            item = _normalize_comment(reply, source)
            key = item.get("id")
            if key and key not in seen and item.get("content"):
                seen.add(key)
                comments.append(item)
            for child in reply.get("replies") or []:
                append_reply(child, "reply")

        for reply in data.get("top_replies") or []:
            append_reply(reply, "top")
        for reply in data.get("replies") or []:
            append_reply(reply, "comment")

        if cursor.get("is_end"):
            break
        new_cursor = cursor.get("next")
        if new_cursor in (None, next_cursor):
            break
        next_cursor = new_cursor

    return {
        "comment_total": total or len(comments),
        "comment_fetched": len(comments),
        "comments": comments,
    }


def get_danmaku(bvid):
    view = get_video_view(bvid)
    result = _first_page_info(view)
    cid = result["cid"]
    index = 1
    total = 0
    items = []
    while True:
        params = {
            "type": 1,  # 弹幕类型
            "oid": cid,  # cid
            "segment_index": index,  # 弹幕分段
        }
        resp = requests.get(url, params=params, headers=headers, timeout=20)
        data = resp.content

        danmaku_seg = Danmaku.DmSegMobileReply()
        danmaku_seg.ParseFromString(data)
        danmakus = danmaku_seg.elems
        if not danmakus:
            break
        for i in danmakus:
            item = dict([[x[0].name, x[1]] for x in i.ListFields()])
            items.append(item)
            total += 1
        index += 1
    result.update(dict(total=total, danmaku=items))
    # pprint(result)
    return result


if __name__ == "__main__":
    get_danmaku("BV1FX4y1C7qk")
