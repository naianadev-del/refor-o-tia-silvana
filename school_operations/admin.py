import json
from django.contrib import admin, messages
from django.core import serializers
from django.urls import path, reverse
from django.shortcuts import get_object_or_404, render
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import (ActivityAuthorization, AuditEvent, AuthorizedPickup, DeletedRecord,
                     MaterialMovement, MeetingRequest, MonthlySummary, PaymentReceipt,
                     PreEnrollmentRequest, SchoolMaterial, WaitingListEntry)

class AuditMixin:
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        AuditEvent.objects.create(
            actor=request.user,
            action="Atualização" if change else "Cadastro",
            object_type=obj._meta.label,
            object_id=str(obj.pk),
            object_label=str(obj)[:200],
            details={"campos_alterados": list(form.changed_data)},
            ip_address=request.META.get("REMOTE_ADDR"),
        )

    def delete_model(self, request, obj):
        snapshot = json.loads(serializers.serialize("json", [obj]))
        DeletedRecord.objects.create(
            original_app=obj._meta.app_label,
            original_model=obj._meta.model_name,
            original_id=str(obj.pk),
            object_label=str(obj)[:200],
            snapshot=snapshot,
            deleted_by=request.user,
        )
        AuditEvent.objects.create(
            actor=request.user, action="Exclusão para lixeira", object_type=obj._meta.label,
            object_id=str(obj.pk), object_label=str(obj)[:200],
            details={"backup_na_lixeira": True}, ip_address=request.META.get("REMOTE_ADDR"),
        )
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset.iterator():
            self.delete_model(request, obj)

@admin.register(AuthorizedPickup)
class AuthorizedPickupAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("full_name", "learner", "guardian", "relationship", "active")
    list_filter = ("active", "relationship")
    search_fields = ("full_name", "learner__name", "guardian__name", "document_number")

@admin.register(MeetingRequest)
class MeetingRequestAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("learner", "guardian", "requested_date", "requested_time", "status")
    list_filter = ("status", "requested_date")
    search_fields = ("learner__name", "guardian__name", "reason")
    readonly_fields = ("created_at",)

@admin.register(ActivityAuthorization)
class ActivityAuthorizationAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("activity_name", "learner", "guardian", "event_date", "status")
    list_filter = ("status", "event_date")
    search_fields = ("activity_name", "learner__name", "guardian__name")

@admin.register(MonthlySummary)
class MonthlySummaryAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("learner", "month", "year", "attendance_percent", "activities_completed", "published")
    list_filter = ("year", "month", "published")
    search_fields = ("learner__name", "guardian__name")
    list_editable = ("published",)

@admin.register(PreEnrollmentRequest)
class PreEnrollmentRequestAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("student_name", "school", "other_school", "guardian_name", "financial_responsible_name", "payment_method", "phone", "desired_shift", "status", "created_at")
    list_filter = ("status", "school", "desired_shift", "payment_method", "created_at")
    search_fields = ("student_name", "guardian_name", "financial_responsible_name", "phone", "email", "other_school", "school__name")
    readonly_fields = ("created_at",)
    filter_horizontal = ("support_needs",)

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if request.user.is_superuser:
            return fieldsets

        return tuple(
            (
                title,
                {
                    **options,
                    "fields": tuple(
                        field
                        for field in options["fields"]
                        if field not in {"support_needs", "support_needs_notes"}
                    ),
                },
            )
            for title, options in fieldsets
        )

    def get_list_filter(self, request):
        list_filter = super().get_list_filter(request)
        if request.user.is_superuser:
            return (*list_filter, "support_needs")
        return list_filter

@admin.register(WaitingListEntry)
class WaitingListEntryAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("student_name", "grade", "desired_shift", "guardian_name", "phone", "status", "registered_on")
    list_filter = ("status", "desired_shift", "registered_on")
    search_fields = ("student_name", "guardian_name", "phone")

@admin.register(SchoolMaterial)
class SchoolMaterialAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("name", "category", "quantity", "unit", "minimum_stock", "stock_status")
    list_filter = ("category",)
    search_fields = ("name", "category")
    readonly_fields = ("updated_at",)
    @admin.display(description="Estoque")
    def stock_status(self, obj): return "Estoque baixo" if obj.low_stock else "Normal"

@admin.register(MaterialMovement)
class MaterialMovementAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("material", "kind", "quantity", "reason", "performed_by", "created_at")
    list_filter = ("kind", "created_at")
    search_fields = ("material__name", "reason")
    readonly_fields = ("created_at",)
    @transaction.atomic
    def save_model(self, request, obj, form, change):
        if change:
            raise ValidationError("Movimentações registradas não podem ser editadas. Registre uma movimentação de ajuste.")
        material = type(obj.material).objects.select_for_update().get(pk=obj.material_id)
        obj.performed_by = request.user
        super().save_model(request, obj, form, change)
        material.quantity += obj.quantity if obj.kind == "ENTRY" else -obj.quantity
        material.save(update_fields=["quantity", "updated_at"])

@admin.register(PaymentReceipt)
class PaymentReceiptAdmin(AuditMixin, admin.ModelAdmin):
    list_display = ("receipt_number", "financial_entry", "payer_name", "issued_on", "print_link")
    search_fields = ("receipt_number", "payer_name", "financial_entry__learner__name")
    readonly_fields = ("created_at",)

    @admin.display(description="Imprimir")
    def print_link(self, obj):
        from django.utils.html import format_html
        return format_html('<a href="{}">Abrir recibo</a>', reverse("admin:school_operations_paymentreceipt_print", args=[obj.pk]))

    def get_urls(self):
        urls = super().get_urls()
        custom = [path("<int:receipt_id>/imprimir/", self.admin_site.admin_view(self.print_receipt), name="school_operations_paymentreceipt_print")]
        return custom + urls

    def print_receipt(self, request, receipt_id):
        receipt = get_object_or_404(PaymentReceipt.objects.select_related("financial_entry__learner"), pk=receipt_id)
        return render(request, "school_operations/receipt_print.html", {"receipt": receipt})

@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "object_type", "object_label", "ip_address")
    list_filter = ("action", "object_type", "created_at")
    search_fields = ("object_label", "object_type", "actor__email")
    readonly_fields = ("created_at",)
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_view_permission(self, request, obj=None): return request.user.is_staff
    def has_delete_permission(self, request, obj=None): return False

@admin.register(DeletedRecord)
class DeletedRecordAdmin(admin.ModelAdmin):
    list_display = ("object_label", "original_app", "original_model", "deleted_by", "deleted_at", "restored")
    list_filter = ("original_app", "original_model", "restored", "deleted_at")
    search_fields = ("object_label", "original_id")
    readonly_fields = ("original_app", "original_model", "original_id", "object_label", "snapshot", "deleted_by", "deleted_at")
    actions = ("restore_selected",)
    @admin.action(description="Restaurar os registros selecionados da lixeira")
    def restore_selected(self, request, queryset):
        restored_count = 0
        errors = []
        for record in queryset.filter(restored=False):
            try:
                for item in serializers.deserialize("json", json.dumps(record.snapshot)):
                    item.save()
                record.restored = True
                record.save(update_fields=["restored"])
                AuditEvent.objects.create(
                    actor=request.user, action="Restauração", object_type=f"{record.original_app}.{record.original_model}",
                    object_id=record.original_id, object_label=record.object_label,
                    details={"origem": "lixeira"}, ip_address=request.META.get("REMOTE_ADDR"),
                )
                restored_count += 1
            except Exception as exc:
                errors.append(f"{record.object_label}: {exc}")
        if restored_count:
            self.message_user(request, f"{restored_count} registro(s) restaurado(s).", messages.SUCCESS)
        for error in errors[:5]:
            self.message_user(request, error, messages.ERROR)
