from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from loans.models import Customer, Loan, LoanLine
from loans.services import check_out_loan, mark_overdue_loans, return_loan


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "contact")
    search_fields = ("name", "contact")


class LoanLineInline(admin.TabularInline):
    model = LoanLine
    extra = 1
    fields = ("asset_type", "quantity", "asset", "container")
    autocomplete_fields = ("asset_type", "asset", "container")


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("code", "kind", "status", "customer", "job_reference", "due_at", "is_overdue")
    list_filter = ("status", "kind")
    search_fields = ("code", "customer__name", "job_reference")
    readonly_fields = ("code", "checked_out_at", "returned_at")
    autocomplete_fields = ("customer",)
    inlines = [LoanLineInline]
    actions = ["check_out_action", "return_action", "mark_overdue_action", "export_csv"]

    @admin.action(description="Eksportér til CSV")
    def export_csv(self, request, queryset):
        from documents.csv_export import export_loans

        return export_loans(queryset)

    @admin.display(boolean=True, description="overskredet")
    def is_overdue(self, obj):
        return obj.is_overdue

    @admin.action(description="Udlever (sæt til udleveret)")
    def check_out_action(self, request, queryset):
        ok, failed = 0, 0
        for loan in queryset:
            try:
                check_out_loan(loan)
                ok += 1
            except ValidationError as exc:
                failed += 1
                self.message_user(request, f"{loan.code}: {exc.message}", level=messages.ERROR)
        if ok:
            self.message_user(request, f"Udleverede {ok} udlejning(er).", level=messages.SUCCESS)

    @admin.action(description="Returnér")
    def return_action(self, request, queryset):
        ok = 0
        for loan in queryset:
            try:
                return_loan(loan)
                ok += 1
            except ValidationError as exc:
                self.message_user(request, f"{loan.code}: {exc.message}", level=messages.ERROR)
        if ok:
            self.message_user(request, f"Returnerede {ok} udlejning(er).", level=messages.SUCCESS)

    @admin.action(description="Markér overskredne")
    def mark_overdue_action(self, request, queryset):
        count = mark_overdue_loans()
        self.message_user(request, f"Markerede {count} udlejning(er) som overskredne.")
