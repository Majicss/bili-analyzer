from django.db import models


class Danmaku(models.Model):
    bvid = models.CharField("视频bv号", max_length=50, unique=True)
    result = models.TextField("视频及弹幕信息")

    def __str__(self):
        return self.bvid

    class Meta:
        db_table = "danmaku"
        verbose_name = "视频弹幕数据表"
        verbose_name_plural = verbose_name #设置后台显示的名称

    def __str__(self):
        return self.bvid
