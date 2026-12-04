"""Phản ứng khi dữ liệu thay đổi (tuần 8).

1. Ticket đổi trạng thái → email người gửi; ticket được gán người mới → email nhân viên.
   Đặt ở signal post_save vì có ba đường sửa ticket (service, form web, serializer API);
   cả ba đều gọi save(), nên không đường nào quên gửi.
2. Ticket / danh mục / người dùng đổi → xoá cache thống kê.

Lưu ý: bulk_create / queryset.update() không phát signal (lệnh seed 10.000 ticket dùng
bulk_create nên không gửi 10.000 email, nhưng cũng không xoá cache → TIMEOUT 5 phút lo).
"""

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.accounts.models import User

from .models import Category, Ticket
from .stats import invalidate_stats


@receiver(post_save, sender=Ticket)
def ticket_saved(sender, instance, created, raw=False, **kwargs):
    if raw:  # loaddata: không gửi email cho dữ liệu nạp từ fixture
        return
    invalidate_stats()

    from .tasks import enqueue, notify_assigned, notify_status_changed

    old_status = getattr(instance, "_loaded_status", None)
    old_assignee = getattr(instance, "_loaded_assignee_id", None)
    if not created and old_status and instance.status != old_status:
        enqueue(notify_status_changed, instance.pk, old_status, instance.status)
    if instance.assignee_id and instance.assignee_id != old_assignee:
        enqueue(notify_assigned, instance.pk, instance.assignee_id)
    instance.remember_state()  # object còn dùng tiếp thì lần save sau so với giá trị mới


@receiver(post_delete, sender=Ticket)
@receiver(post_save, sender=Category)
@receiver(post_delete, sender=Category)
@receiver(post_save, sender=User)
@receiver(post_delete, sender=User)
def stats_source_changed(sender, **kwargs):
    if kwargs.get("raw"):
        return
    # Mỗi lần đăng nhập Django lưu User với update_fields={"last_login"}: không ảnh hưởng
    # thống kê, không xoá cache (nếu không, trang thống kê gần như không bao giờ trúng cache).
    if set(kwargs.get("update_fields") or ()) == {"last_login"}:
        return
    invalidate_stats()
