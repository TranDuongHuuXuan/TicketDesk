import logging
from pathlib import Path

from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import Attachment
from .permissions import is_manager, visible_tickets_for
from .serializers import (
    AUDIO_EXTENSIONS,
    DOCUMENT_EXTENSIONS,
    IMAGE_EXTENSIONS,
    AttachmentBatchUploadSerializer,
    AttachmentCreateSerializer,
    AttachmentSerializer,
)


logger = logging.getLogger(__name__)


def _delete_stored_attachment(storage, name):
    try:
        storage.delete(name)
    except Exception:
        logger.exception("Could not delete attachment object %s", name)


class TicketAttachmentListCreateView(generics.GenericAPIView):
    permission_classes = (IsAuthenticated,)
    queryset = Attachment.objects.none()  # chỉ để drf-spectacular biết model; dữ liệu lọc trong get()
    parser_classes = (MultiPartParser, FormParser)

    def get_ticket(self):
        return get_object_or_404(
            visible_tickets_for(self.request.user),
            pk=self.kwargs["ticket_id"],
        )

    @extend_schema(
        tags=["Ticket Attachments"],
        summary="List attachments for a ticket",
        description="Visible to the ticket creator, assignee, or a TicketDesk manager.",
        responses={
            200: AttachmentSerializer(many=True),
            401: OpenApiResponse(description="Authentication required."),
        },
    )
    def get(self, request, *args, **kwargs):
        ticket = self.get_ticket()
        attachments = Attachment.objects.filter(ticket=ticket).select_related("uploaded_by")
        return Response(
            AttachmentSerializer(
                attachments,
                many=True,
                context={"request": request},
            ).data
        )

    @extend_schema(
        tags=["Ticket Attachments"],
        summary="Upload an attachment to a ticket",
        description=(
            "Accepts one file with file_type, or up to five repeated `files` fields. "
            "A user who can access the ticket may upload. The current Attachment model allows "
            "PNG/JPG/JPEG/WebP, MP3/WAV/OGG, PDF, and DOCX, with a 5 MB limit per file."
        ),
        request=AttachmentBatchUploadSerializer,
        responses={
            201: AttachmentSerializer(many=True),
            400: OpenApiResponse(description="File validation failed."),
            401: OpenApiResponse(description="Authentication required."),
            403: OpenApiResponse(
                description="The user cannot upload to this ticket."
            ),
            404: OpenApiResponse(description="Ticket not found or not visible to this user."),
        },
    )
    def post(self, request, *args, **kwargs):
        ticket = self.get_ticket()
        if not is_manager(request.user) and not (
            ticket.created_by_id == request.user.id
            or ticket.assignee_id == request.user.id
        ):
            raise PermissionDenied("You do not have permission to upload to this ticket.")

        batch_files = request.FILES.getlist("files")
        if batch_files:
            batch_serializer = AttachmentBatchUploadSerializer(data={"files": batch_files})
            batch_serializer.is_valid(raise_exception=True)
            validated_uploads = []
            for uploaded_file in batch_serializer.validated_data["files"]:
                extension = Path(uploaded_file.name).suffix.lower().lstrip(".")
                if extension in IMAGE_EXTENSIONS:
                    file_type = "image"
                elif extension in AUDIO_EXTENSIONS:
                    file_type = "audio"
                elif extension in DOCUMENT_EXTENSIONS:
                    file_type = "document"
                else:
                    raise ValidationError(
                        "This format is not supported by the current Attachment model."
                    )
                serializer = AttachmentCreateSerializer(
                    data={"file": uploaded_file, "file_type": file_type}
                )
                serializer.is_valid(raise_exception=True)
                validated_uploads.append(serializer.validated_data)

            created = []
            try:
                with transaction.atomic():
                    for upload_data in validated_uploads:
                        attachment = Attachment(
                            ticket=ticket,
                            uploaded_by=request.user,
                            **upload_data,
                        )
                        created.append(attachment)
                        attachment.save()
            except Exception:
                for attachment in created:
                    if attachment.file.name:
                        attachment.file.delete(save=False)
                raise

            return Response(
                AttachmentSerializer(
                    created,
                    many=True,
                    context={"request": request},
                ).data,
                status=status.HTTP_201_CREATED,
            )

        serializer = AttachmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attachment = serializer.save(ticket=ticket, uploaded_by=request.user)
        return Response(
            [AttachmentSerializer(attachment, context={"request": request}).data],
            status=status.HTTP_201_CREATED,
        )


class TicketAttachmentDetailView(APIView):
    permission_classes = (IsAuthenticated,)

    def get_attachment(self, request, ticket_id, attachment_id):
        ticket = get_object_or_404(visible_tickets_for(request.user), pk=ticket_id)
        return get_object_or_404(Attachment, ticket=ticket, pk=attachment_id)

    @extend_schema(
        tags=["Ticket Attachments"],
        summary="Download a ticket attachment",
        responses={
            200: OpenApiResponse(
                response={"type": "string", "format": "binary"},
                description="Attachment file stream.",
            ),
            404: OpenApiResponse(description="Ticket or attachment not found."),
        },
    )
    def get(self, request, ticket_id, attachment_id):
        attachment = self.get_attachment(request, ticket_id, attachment_id)
        file_handle = attachment.file.open("rb")
        filename = Path(attachment.file.name).name
        return FileResponse(file_handle, as_attachment=True, filename=filename)

    @extend_schema(
        tags=["Ticket Attachments"],
        summary="Delete an attachment",
        description="Only the user who uploaded the file or a manager may delete it.",
        responses={
            204: OpenApiResponse(description="Attachment deleted."),
            403: OpenApiResponse(description="Only its uploader or a manager may delete it."),
            404: OpenApiResponse(description="Ticket or attachment not found."),
        },
    )
    def delete(self, request, ticket_id, attachment_id):
        attachment = self.get_attachment(request, ticket_id, attachment_id)
        if not is_manager(request.user) and attachment.uploaded_by_id != request.user.id:
            raise PermissionDenied("Only the uploader or a manager may delete this attachment.")

        storage = attachment.file.storage
        stored_name = attachment.file.name
        with transaction.atomic():
            attachment.delete()
            transaction.on_commit(
                lambda: _delete_stored_attachment(storage, stored_name)
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
