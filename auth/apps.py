from django.apps import AppConfig


class AuthConfig(AppConfig):
    name = "auth"
    label = "my_auth"
    verbose_name: str = "用户数据"
