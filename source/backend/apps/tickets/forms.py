from django import forms

from apps.accounts.models import User

from .models import Comment, Ticket


class TicketForm(forms.ModelForm):
    """Fields a requester may fill in when creating or editing their own ticket."""

    class Meta:
        model = Ticket
        fields = ["title", "description", "category", "priority"]
        labels = {
            "title": "Tiêu đề",
            "description": "Mô tả",
            "category": "Danh mục",
            "priority": "Mức ưu tiên",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 6})}

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 5:
            raise forms.ValidationError("Tiêu đề tối thiểu 5 ký tự.")
        return title


class TicketManagerForm(TicketForm):
    """Managers can also change the status directly."""

    class Meta(TicketForm.Meta):
        fields = [*TicketForm.Meta.fields, "status"]
        labels = {**TicketForm.Meta.labels, "status": "Trạng thái"}


class TicketStatusForm(forms.ModelForm):
    """Support agents only move a ticket through its workflow."""

    class Meta:
        model = Ticket
        fields = ["status", "priority"]
        labels = {"status": "Trạng thái", "priority": "Mức ưu tiên"}


class QuickStatusForm(forms.Form):
    status = forms.ChoiceField(label="Trạng thái", choices=Ticket.Status.choices)


class AssignForm(forms.Form):
    assignee = forms.ModelChoiceField(
        label="Gán cho",
        queryset=User.objects.filter(role=User.Role.SUPPORT_AGENT, is_active=True).order_by(
            "username"
        ),
    )


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["content"]
        labels = {"content": "Bình luận"}
        widgets = {"content": forms.Textarea(attrs={"rows": 3})}

    def clean_content(self):
        content = self.cleaned_data["content"].strip()
        if not content:
            raise forms.ValidationError("Nội dung không được để trống.")
        return content


class TicketFilterForm(forms.Form):
    q = forms.CharField(label="Tìm kiếm", required=False)
    status = forms.ChoiceField(
        label="Trạng thái", required=False, choices=[("", "Tất cả"), *Ticket.Status.choices]
    )
    priority = forms.TypedChoiceField(
        label="Ưu tiên",
        required=False,
        coerce=int,
        empty_value=None,
        choices=[("", "Tất cả"), *Ticket.Priority.choices],
    )
