from django.urls import path
from .views import *

urlpatterns = [
    path("user", get_user_view),  # 获取用户信息
    path("user/login", login_view),  # 登录
    path("user/register", signup),  # 注册
]
