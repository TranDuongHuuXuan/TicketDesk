from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class AccountCreateForm(UserCreationForm):
    """Admin cấp tài khoản cho nhân viên/khách hàng nội bộ."""

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "role")
        labels = {
            "username": "Tên đăng nhập",
            "first_name": "Tên",
            "last_name": "Họ",
            "email": "Email",
            "role": "Vai trò",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.fields["password1"].label = "Mật khẩu ban đầu"
        self.fields["password2"].label = "Nhập lại mật khẩu"
        self.fields["password1"].help_text = "Người dùng nên đổi mật khẩu sau lần đăng nhập đầu."
        self.fields["password2"].help_text = ""
        self.fields["username"].help_text = ""
