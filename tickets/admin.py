from django.contrib import admin

from .models import Category, Ticket, TicketEvent

admin.site.site_header = "Qoldau әкімшілігі"
admin.site.site_title = "Qoldau"
admin.site.index_title = "Жүйелік деректер"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ["name"]


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Ticket)
class TicketAdmin(ReadOnlyAdmin):
    list_display = ["id", "title", "category", "status", "author", "assignee"]
    list_filter = ["status", "priority", "category"]
    search_fields = ["title", "description", "author__username"]


@admin.register(TicketEvent)
class TicketEventAdmin(ReadOnlyAdmin):
    list_display = ["ticket", "action", "status", "actor", "created_at"]
    list_filter = ["action", "status"]
    search_fields = ["ticket__title", "actor__username"]