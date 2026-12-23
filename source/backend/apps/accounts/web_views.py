from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count
from django.http import HttpRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView

from . import login_limit
from .forms import AccountCreateForm
from .models import User
from .permissions import is_account_admin


class AccountAdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    request: HttpRequest  # stub của mixin không khai báo request

    def test_func(self):
        return is_account_admin(self.request.user)


class AccountListView(AccountAdminRequiredMixin, ListView):
    template_name = "accounts/account_list.html"
    context_object_name = "accounts"
    paginate_by = 30

    def get_queryset(self):
        queryset = User.objects.annotate(ticket_count=Count("created_tickets")).order_by(
            "role", "username"
        )
        role = self.request.GET.get("role")
        if role in User.Role.values:
            queryset = queryset.filter(role=role)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["roles"] = User.Role.choices
        context["current_role"] = self.request.GET.get("role", "")
        return context


class AccountCreateView(AccountAdminRequiredMixin, CreateView):
    object: User  # có giá trị sau form_valid()
    form_class = AccountCreateForm
    template_name = "accounts/account_form.html"
    success_url = reverse_lazy("accounts:list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Đã tạo tài khoản {self.object.username}.")
        return response


class AccountToggleActiveView(AccountAdminRequiredMixin, View):
    """Khoá / mở khoá tài khoản. Gọi bằng HTMX thì chỉ trả lại một dòng của bảng."""

    def post(self, request, pk):
        account = get_object_or_404(User, pk=pk)
        if account == request.user:
            messages.error(request, "Không thể tự khoá tài khoản của mình.")
        else:
            account.is_active = not account.is_active
            account.save(update_fields=["is_active"])
        if request.headers.get("HX-Request"):
            # Đọc lại kèm annotate giống trang danh sách (vẫn 1 query).
            account = User.objects.annotate(ticket_count=Count("created_tickets")).get(pk=pk)
            return render(request, "accounts/_account_row.html", {"account": account})
        return redirect("accounts:list")


class RateLimitedLoginView(auth_views.LoginView):
    """Trang đăng nhập web có giới hạn số lần sai (tuần 11, xem login_limit.py).

    Bị chặn thì trả 429 kèm thông báo, không kiểm tra mật khẩu — kể cả khi mật khẩu đúng,
    nếu không kẻ dò mật khẩu vẫn biết được lúc nào mình đoán trúng.
    """

    def post(self, request, *args, **kwargs):
        username = request.POST.get("username", "")
        if login_limit.is_blocked(request, username):
            # Form KHÔNG gắn dữ liệu POST: gắn vào là form.errors sẽ gọi authenticate(),
            # tức vẫn kiểm tra mật khẩu dù đã chặn.
            form = self.get_form_class()(request=request, initial={"username": username})
            context = self.get_context_data(
                form=form, blocked_message=login_limit.blocked_message()
            )
            response = self.render_to_response(context, status=429)
            response["Retry-After"] = str(settings.LOGIN_FAILURE_WINDOW)
            return response
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        login_limit.register_failure(self.request, self.request.POST.get("username", ""))
        return super().form_invalid(form)

    def form_valid(self, form):
        login_limit.reset(self.request, form.get_user().get_username())
        return super().form_valid(form)
