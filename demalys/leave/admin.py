from django.contrib import admin

from .models import LeaveBalance, LeaveRequest, LeaveType

admin.site.site_header = "Demalys әкімшілігі"
admin.site.site_title = "Demalys"


@admin.register(LeaveType)
class LeaveTypeAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(LeaveBalance)
class LeaveBalanceAdmin(admin.ModelAdmin):
    list_display = ["employee", "leave_type", "remaining_days"]
    list_filter = ["leave_type"]
    search_fields = ["employee__username", "employee__first_name", "employee__last_name"]
    autocomplete_fields = ["employee", "leave_type"]

    def get_readonly_fields(self, request, obj=None):
        return ["employee", "leave_type"] if obj else []


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ["id", "balance", "start_date", "end_date", "status", "reviewer"]
    list_filter = ["status", "balance__leave_type"]
    search_fields = ["balance__employee__username"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False