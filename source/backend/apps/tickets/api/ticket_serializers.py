from rest_framework import serializers

from apps.accounts.models import User

from ..models import Attachment, Category, Comment, Ticket


def validate_ticket_title(value: str) -> str:
    """Cùng quy tắc với form web (TicketForm.clean_title)."""
    value = value.strip()
    if len(value) < 5:
        raise serializers.ValidationError("Tiêu đề tối thiểu 5 ký tự.")
    return value


def validate_ticket_description(value: str) -> str:
    value = value.strip()
    if not value:
        raise serializers.ValidationError("Mô tả không được để trống.")
    return value


class CategoryRelatedField(serializers.PrimaryKeyRelatedField):
    """Accept a category ID and return a compact category object in responses."""

    def use_pk_only_optimization(self):
        # The representation needs category.name, so DRF must pass the real object,
        # not a PKOnlyObject (which only carries .pk).
        return False

    def to_representation(self, value):
        return {"id": value.pk, "name": value.name}


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "role")


class CommentSummarySerializer(serializers.ModelSerializer):
    author = UserSummarySerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "author", "content", "created_at")


class TicketAttachmentSummarySerializer(serializers.ModelSerializer):
    original_name = serializers.SerializerMethodField()
    file_size = serializers.SerializerMethodField()
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = ("id", "original_name", "file_type", "file_size", "file_url", "created_at")

    def get_original_name(self, attachment) -> str:
        return attachment.file.name.rsplit("/", 1)[-1]

    def get_file_size(self, attachment) -> int:
        return attachment.file.size

    def get_file_url(self, attachment) -> str:
        return attachment.file.url


class TicketReadSerializer(serializers.ModelSerializer):
    category = CategoryRelatedField(read_only=True)
    created_by = UserSummarySerializer(read_only=True)
    assignee = UserSummarySerializer(read_only=True)
    comments = CommentSummarySerializer(many=True, read_only=True)
    attachments = TicketAttachmentSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Ticket
        fields = (
            "id",
            "title",
            "description",
            "status",
            "priority",
            "category",
            "created_by",
            "assignee",
            "comments",
            "attachments",
            "created_at",
            "updated_at",
        )


class TicketCreateSerializer(serializers.ModelSerializer):
    category = CategoryRelatedField(queryset=Category.objects.all())

    class Meta:
        model = Ticket
        fields = ("title", "description", "category")

    def validate_title(self, value):
        return validate_ticket_title(value)

    def validate_description(self, value):
        return validate_ticket_description(value)

    def validate(self, attrs):
        unexpected = set(self.initial_data.keys()) - {"title", "description", "category"}
        if unexpected:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be supplied when creating a ticket."
                    for field in sorted(unexpected)
                }
            )
        return attrs


class TicketUpdateSerializer(serializers.ModelSerializer):
    category = CategoryRelatedField(queryset=Category.objects.all(), required=False)

    def validate_title(self, value):
        return validate_ticket_title(value)

    def validate_description(self, value):
        return validate_ticket_description(value)

    class Meta:
        model = Ticket
        fields = ("title", "description", "status", "priority", "category")
        extra_kwargs = {
            "title": {"required": False},
            "description": {"required": False},
            "status": {"required": False},
            "priority": {"required": False},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if not request:
            return
        user = request.user
        role = getattr(user, "role", None)
        if user.is_superuser or role in (User.Role.MANAGER, User.Role.ADMIN):
            allowed = {"title", "description", "category", "status", "priority"}
        elif role == User.Role.REQUESTER:
            allowed = {"title", "description", "category"}
        else:
            allowed = {"status", "priority"}

        for field_name in set(self.fields) - allowed:
            self.fields.pop(field_name)
        if self.instance is not None and not self.partial:
            for field_name in allowed:
                if field_name in self.fields:
                    self.fields[field_name].required = True

    def validate(self, attrs):
        user = self.context["request"].user
        role = getattr(user, "role", None)
        if user.is_superuser or role in (User.Role.MANAGER, User.Role.ADMIN):
            allowed = {"title", "description", "category", "status", "priority"}
        elif role == User.Role.REQUESTER:
            allowed = {"title", "description", "category"}
        else:
            allowed = {"status", "priority"}

        submitted = set(self.initial_data.keys())
        forbidden = submitted - allowed
        if forbidden:
            raise serializers.ValidationError(
                {
                    field: "You do not have permission to change this field."
                    for field in sorted(forbidden)
                }
            )
        return attrs


class TicketAssignSerializer(serializers.Serializer):
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.SUPPORT_AGENT),
    )


class TicketStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Ticket.Status.choices)



class CategorySerializer(serializers.ModelSerializer):
    ticket_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Category
        fields = ("id", "name", "ticket_count")
        read_only_fields = ("id", "ticket_count")

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("Tên danh mục tối thiểu 2 ký tự.")
        duplicate = Category.objects.filter(name__iexact=value)
        if self.instance is not None:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError("Tên danh mục đã tồn tại.")
        return value


class CommentSerializer(serializers.ModelSerializer):
    """Bình luận công khai. Người viết và ticket lấy từ request/URL, client không gửi được."""

    author = UserSummarySerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "ticket", "author", "content", "created_at")
        read_only_fields = ("id", "ticket", "author", "created_at")

    def validate_content(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Nội dung không được để trống.")
        if len(value) > 5000:
            raise serializers.ValidationError("Nội dung tối đa 5000 ký tự.")
        return value
