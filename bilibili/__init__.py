import logging
import os

from aip import AipNlp
from snownlp import SnowNLP as NLP

logger = logging.getLogger(__name__)


def sentiment(text, result=None):
    sentiments = NLP(text).sentiments
    result = [sentiments] * 2
    if sentiments >= 0.5:
        result[1] = 1 - sentiments
    else:
        result[0] = 1 - sentiments
    return result


def bd_sentiment(text, result=None):
    snippet = (text or "")[:80]
    try:
        APP_ID = os.getenv("BAIDU_NLP_APP_ID", "")
        API_KEY = os.getenv("BAIDU_NLP_API_KEY", "")
        SECRET_KEY = os.getenv("BAIDU_NLP_SECRET_KEY", "")
        if not all((APP_ID, API_KEY, SECRET_KEY)):
            return sentiment(text)
        client = AipNlp(APP_ID, API_KEY, SECRET_KEY)
        t = client.sentimentClassify(text)["items"][0]
        result = [t["positive_prob"], t["negative_prob"]]
        logger.info(
            "情感分析 source=baidu_nlp chars=%s snippet=%r",
            len(text or ""),
            snippet,
        )
    except Exception as e:
        logger.warning(
            "情感分析 source=local_mynlp (百度失败: %s) chars=%s snippet=%r",
            e,
            len(text or ""),
            snippet,
            exc_info=True,
        )
        return sentiment(text)
    return result
