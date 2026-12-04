from django.conf import settings


def environment(request):
    # Chỉ hiện gợi ý tài khoản mẫu ở môi trường dev.
    return {"show_demo_accounts": settings.DEBUG}
