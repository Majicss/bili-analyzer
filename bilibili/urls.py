from django.urls import path
from .views import *


urlpatterns = [
    path("moderate_text_openai", moderate_text_openai), # 文本审核
    path("get_video_danmaku", get_video_danmaku),
    path("get_danmaku_line", get_danmaku_line),
    path("get_danmaku_wordcloud", get_danmaku_wordcloud),
    path("get_danmaku_user_bar", get_danmaku_user_bar),
    path("get_danmaku_pie", get_danmaku_pie),
    path("get_comment_line", get_comment_line),
    path("get_comment_wordcloud", get_comment_wordcloud),
    path("get_comment_user_bar", get_comment_user_bar),
    path("get_comment_pie", get_comment_pie),
    path("get_video_danmaku_with_violence", get_video_danmaku_with_violence),
    path("get_video_comments_with_violence", get_video_comments_with_violence),
    path("get_danmaku_violence_pie", get_danmaku_violence_pie),
    path("get_comment_violence_pie", get_comment_violence_pie),
    path("get_danmaku_violence_bar", get_danmaku_violence_bar),
    path("get_statistics", get_statistics),
    path("get_detection_records", get_detection_records),
    path("get_bullet_comment_report", get_bullet_comment_report),
    path("export_bullet_comment_report", export_bullet_comment_report),
    path("get_narrative_bullet_report", get_narrative_bullet_report),
    path("export_narrative_bullet_report", export_narrative_bullet_report),
    path("get_combined_report", get_combined_report),
    path("export_combined_report", export_combined_report),
]


