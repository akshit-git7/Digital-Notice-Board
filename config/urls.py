from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static

from notices import views


urlpatterns = [

    # Django admin
    path('admin/', admin.site.urls),

    # Public Notice Board
    path('', views.home, name='home'),
    path('notice/<int:id>/', views.notice_detail, name='notice_detail'),

    # Administrator Authentication
    path('admin-login/', views.admin_login, name='admin_login'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-logout/', views.admin_logout, name='admin_logout'),

    # Notice Management
    path('admin-dashboard/add-notice/', views.add_notice, name='add_notice'),
    path('admin-dashboard/edit-notice/<int:id>/', views.edit_notice, name='edit_notice'),
    path('admin-dashboard/delete-notice/<int:id>/', views.delete_notice, name='delete_notice'),

    # Category Management
    path('admin-dashboard/categories/', views.manage_categories, name='manage_categories'),
    path('admin-dashboard/categories/add/', views.add_category, name='add_category'),
    path('admin-dashboard/categories/edit/<int:id>/', views.edit_category, name='edit_category'),
    path('admin-dashboard/categories/delete/<int:id>/', views.delete_category, name='delete_category'),

    # Department Management
    path('admin-dashboard/departments/', views.manage_departments, name='manage_departments'),
    path('admin-dashboard/departments/add/', views.add_department, name='add_department'),
    path('admin-dashboard/departments/edit/<int:id>/', views.edit_department, name='edit_department'),
    path('admin-dashboard/departments/delete/<int:id>/', views.delete_department, name='delete_department'),

    # Staff Account Management - Super Admin Only
    path('admin-dashboard/staff/', views.manage_staff, name='manage_staff'),
    path('admin-dashboard/staff/add/', views.add_staff, name='add_staff'),
    path('admin-dashboard/staff/edit/<int:id>/', views.edit_staff, name='edit_staff'),
    path('admin-dashboard/staff/reset-password/<int:id>/', views.reset_staff_password, name='reset_staff_password'),
    path('admin-dashboard/staff/toggle-status/<int:id>/', views.toggle_staff_status, name='toggle_staff_status'),

]


# Serve uploaded media files during development
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )