"""Factory sinh dữ liệu test (tuần 7: factory_boy + Faker).

Mỗi factory tạo một đối tượng HỢP LỆ với giá trị mặc định. Trong test chỉ ghi những
trường quan trọng với kịch bản, ví dụ: TicketFactory(status=Ticket.Status.CLOSED).
"""

import factory
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.models import User
from apps.tickets.models import Attachment, Category, Comment, Ticket

PASSWORD = "Test@12345"


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User
        django_get_or_create = ("username",)

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda o: f"{o.username}@example.com")
    first_name = factory.Faker("first_name", locale="vi_VN")
    last_name = factory.Faker("last_name", locale="vi_VN")
    role = User.Role.REQUESTER
    is_active = True
    password = factory.django.Password(PASSWORD)  # băm sẵn, đăng nhập được bằng PASSWORD

    class Params:
        # UserFactory(agent=True) thay cho UserFactory(role=User.Role.SUPPORT_AGENT)
        agent = factory.Trait(role=User.Role.SUPPORT_AGENT)
        manager = factory.Trait(role=User.Role.MANAGER)
        admin = factory.Trait(role=User.Role.ADMIN)


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category
        django_get_or_create = ("name",)

    name = factory.Sequence(lambda n: f"Danh mục {n}")


class TicketFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Ticket

    title = factory.Faker("sentence", nb_words=5, locale="vi_VN")
    description = factory.Faker("paragraph", locale="vi_VN")
    category = factory.SubFactory(CategoryFactory)
    created_by = factory.SubFactory(UserFactory)
    assignee = None

    class Params:
        # TicketFactory(assigned=True): đã gán cho một nhân viên hỗ trợ, đang xử lý.
        assigned = factory.Trait(
            assignee=factory.SubFactory(UserFactory, agent=True),
            status=Ticket.Status.IN_PROGRESS,
        )
        closed = factory.Trait(status=Ticket.Status.CLOSED)


class CommentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Comment

    ticket = factory.SubFactory(TicketFactory)
    author = factory.SelfAttribute("ticket.created_by")
    content = factory.Faker("sentence", locale="vi_VN")


class AttachmentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Attachment

    ticket = factory.SubFactory(TicketFactory)
    uploaded_by = factory.SelfAttribute("ticket.created_by")
    file = factory.LazyFunction(
        lambda: SimpleUploadedFile("bao-loi.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    )
    file_type = Attachment.FileType.DOCUMENT
