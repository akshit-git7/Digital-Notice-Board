from django.contrib import admin
from .models import Notice, Category, Department, StaffProfile


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name',
        'description'
    )

    search_fields = ('name',)


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'role',
        'department'
    )

    list_filter = (
        'role',
        'department'
    )

    search_fields = (
        'user__username',
        'user__email'
    )

    list_select_related = (
        'user',
        'department'
    )


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):

    list_display = (
        'title',
        'department',
        'category_ref',
        'priority',
        'published_date',
        'expiry_date'
    )

    list_filter = (
        'department',
        'category_ref',
        'priority'
    )

    search_fields = (
        'title',
        'description'
    )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name'
    )

    search_fields = ('name',)