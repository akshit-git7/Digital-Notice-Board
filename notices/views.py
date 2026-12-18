import re
from pathlib import Path

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import (
    authenticate,
    login,
    logout,
    get_user_model,
)
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.contrib import messages
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from .models import Notice, Category, Attachment, Department, StaffProfile
from .forms import NoticeForm


User = get_user_model()


# --------------------------------------------------
# STAFF PERMISSION HELPERS
# --------------------------------------------------

def get_staff_profile(user):
    try:
        return user.staff_profile
    except (AttributeError, StaffProfile.DoesNotExist):
        return None


def is_super_admin(user):
    if not user.is_authenticated or not user.is_staff:
        return False

    profile = get_staff_profile(user)

    return profile is not None and profile.role == 'Super Admin'


def is_authorized_staff(user):
    if not user.is_authenticated or not user.is_staff:
        return False

    profile = get_staff_profile(user)

    if profile is None:
        return False

    if profile.role == 'Super Admin':
        return True

    if profile.role in ['HOD', 'Coordinator']:
        return profile.department is not None

    return False


def get_managed_notices(user):
    profile = get_staff_profile(user)

    if profile is None:
        return Notice.objects.none()

    notices = Notice.objects.select_related(
        'category_ref',
        'department',
        'created_by'
    )

    if profile.role == 'Super Admin':
        return notices

    if profile.role in ['HOD', 'Coordinator']:
        return notices.filter(department=profile.department)

    return Notice.objects.none()


# --------------------------------------------------
# CATEGORY COLOUR VALIDATION
# --------------------------------------------------

def is_valid_hex_color(color):
    return bool(re.fullmatch(r'#[0-9a-fA-F]{6}', color))


# --------------------------------------------------
# ATTACHMENT HELPER
# --------------------------------------------------

def save_notice_attachments(notice, uploaded_files):

    allowed_extensions = ['.pdf', '.jpg', '.jpeg', '.png']

    for uploaded_file in uploaded_files:
        extension = Path(uploaded_file.name).suffix.lower()

        if extension not in allowed_extensions:
            raise ValueError(
                'Only PDF, JPG, JPEG and PNG files are allowed.'
            )

    for uploaded_file in uploaded_files:
        Attachment.objects.create(
            notice=notice,
            file=uploaded_file
        )


# --------------------------------------------------
# PUBLIC NOTICE BOARD
# --------------------------------------------------

def home(request):

    current_time = timezone.now()

    notices = Notice.objects.select_related(
        'category_ref',
        'department'
    ).filter(
        Q(expiry_date__isnull=True) |
        Q(expiry_date__gt=current_time)
    )

    categories = Category.objects.all().order_by('name')
    departments = Department.objects.all().order_by('name')

    search_query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '')
    department_id = request.GET.get('department', '')

    if search_query:
        notices = notices.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    if category_id:
        notices = notices.filter(category_ref_id=category_id)

    if department_id:
        notices = notices.filter(department_id=department_id)

    return render(request, 'notices/home.html', {
        'notices': notices,
        'categories': categories,
        'departments': departments,
        'search_query': search_query,
        'selected_category': category_id,
        'selected_department': department_id,
    })


# --------------------------------------------------
# PUBLIC NOTICE DETAILS
# --------------------------------------------------

def notice_detail(request, id):

    current_time = timezone.now()

    notice = get_object_or_404(
        Notice.objects.select_related(
            'category_ref',
            'department',
            'created_by'
        ).filter(
            Q(expiry_date__isnull=True) |
            Q(expiry_date__gt=current_time)
        ),
        id=id
    )

    return render(request, 'notices/detail.html', {
        'notice': notice
    })


# --------------------------------------------------
# ADMINISTRATOR LOGIN
# --------------------------------------------------

def admin_login(request):

    if request.user.is_authenticated and is_authorized_staff(request.user):
        return redirect('admin_dashboard')

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None and is_authorized_staff(user):
            login(request, user)
            return redirect('admin_dashboard')

        return render(request, 'notices/admin_login.html', {
            'error': 'Invalid username or password, or your account is not authorized.'
        })

    return render(request, 'notices/admin_login.html')


# --------------------------------------------------
# ADMINISTRATOR DASHBOARD
# --------------------------------------------------

@user_passes_test(is_authorized_staff, login_url='admin_login')
def admin_dashboard(request):

    profile = get_staff_profile(request.user)
    notices = get_managed_notices(request.user)

    return render(request, 'notices/admin_dashboard.html', {
        'notices': notices,
        'staff_profile': profile,
        'is_super_admin': profile.role == 'Super Admin',
    })


# --------------------------------------------------
# ADMINISTRATOR LOGOUT
# --------------------------------------------------

def admin_logout(request):

    if request.method == 'POST':
        logout(request)
        return redirect('admin_login')

    return redirect('admin_dashboard')


# --------------------------------------------------
# ADD NOTICE
# --------------------------------------------------

@user_passes_test(is_authorized_staff, login_url='admin_login')
def add_notice(request):

    if request.method == 'POST':

        form = NoticeForm(
            request.POST,
            request.FILES,
            user=request.user
        )

        if form.is_valid():

            try:
                with transaction.atomic():

                    notice = form.save(commit=False)
                    notice.created_by = request.user
                    notice.save()

                    uploaded_files = request.FILES.getlist('attachments')

                    save_notice_attachments(notice, uploaded_files)

                messages.success(
                    request,
                    'Notice added successfully.'
                )

                return redirect('admin_dashboard')

            except ValueError as error:
                messages.error(request, str(error))

    else:
        form = NoticeForm(user=request.user)

    return render(request, 'notices/add_notice.html', {
        'form': form
    })


# --------------------------------------------------
# EDIT NOTICE
# --------------------------------------------------

@user_passes_test(is_authorized_staff, login_url='admin_login')
def edit_notice(request, id):

    notice = get_object_or_404(
        get_managed_notices(request.user),
        id=id
    )

    if request.method == 'POST':

        form = NoticeForm(
            request.POST,
            request.FILES,
            instance=notice,
            user=request.user
        )

        if form.is_valid():

            try:
                with transaction.atomic():

                    form.save()

                    uploaded_files = request.FILES.getlist('attachments')

                    save_notice_attachments(notice, uploaded_files)

                messages.success(
                    request,
                    'Notice updated successfully.'
                )

                return redirect('admin_dashboard')

            except ValueError as error:
                messages.error(request, str(error))

    else:
        form = NoticeForm(
            instance=notice,
            user=request.user
        )

    return render(request, 'notices/edit_notice.html', {
        'form': form,
        'notice': notice
    })


# --------------------------------------------------
# DELETE NOTICE
# --------------------------------------------------

@user_passes_test(is_authorized_staff, login_url='admin_login')
def delete_notice(request, id):

    if request.method == 'POST':

        notice = get_object_or_404(
            get_managed_notices(request.user),
            id=id
        )

        notice.delete()

        messages.success(
            request,
            'Notice deleted successfully.'
        )

    return redirect('admin_dashboard')


# --------------------------------------------------
# CATEGORY MANAGEMENT
# SUPER ADMIN ONLY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def manage_categories(request):

    categories = Category.objects.all().order_by('name')

    return render(request, 'notices/manage_categories.html', {
        'categories': categories
    })


# --------------------------------------------------
# ADD CATEGORY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def add_category(request):

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        color = request.POST.get('color', '#2563eb').strip()

        if not name:
            messages.error(request, 'Category name cannot be empty.')

        elif Category.objects.filter(name__iexact=name).exists():
            messages.error(request, 'This category already exists.')

        elif not is_valid_hex_color(color):
            messages.error(request, 'Please select a valid category colour.')

        else:
            Category.objects.create(
                name=name,
                description=description,
                color=color
            )

            messages.success(
                request,
                'Category added successfully.'
            )

    return redirect('manage_categories')


# --------------------------------------------------
# EDIT CATEGORY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def edit_category(request, id):

    category = get_object_or_404(Category, id=id)

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        color = request.POST.get('color', '#2563eb').strip()

        if not name:
            messages.error(request, 'Category name cannot be empty.')

        elif Category.objects.filter(
            name__iexact=name
        ).exclude(id=category.id).exists():

            messages.error(request, 'This category already exists.')

        elif not is_valid_hex_color(color):
            messages.error(request, 'Please select a valid category colour.')

        else:

            category.name = name
            category.description = description
            category.color = color
            category.save()

            messages.success(
                request,
                'Category updated successfully.'
            )

        return redirect('manage_categories')

    return redirect('manage_categories')


# --------------------------------------------------
# DELETE CATEGORY
# --------------------------------------------------

# --------------------------------------------------
# DELETE CATEGORY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def delete_category(request, id):

    if request.method == 'POST':

        category = get_object_or_404(Category, id=id)

        try:
            category.delete()

            messages.success(
                request,
                'Category deleted successfully.'
            )

        except ProtectedError:
            messages.error(
                request,
                'This category cannot be deleted because it is being used by a notice.'
            )

    return redirect('/admin-dashboard/categories/?show_delete=1#category-list')


# --------------------------------------------------
# DEPARTMENT MANAGEMENT
# SUPER ADMIN ONLY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def manage_departments(request):

    departments = Department.objects.all().order_by('name')

    return render(request, 'notices/manage_departments.html', {
        'departments': departments
    })


# --------------------------------------------------
# ADD DEPARTMENT
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def add_department(request):

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()

        if not name:
            messages.error(request, 'Department name cannot be empty.')

        elif Department.objects.filter(name__iexact=name).exists():
            messages.error(request, 'This department already exists.')

        else:
            Department.objects.create(
                name=name,
                description=description
            )

            messages.success(
                request,
                'Department added successfully.'
            )

    return redirect('manage_departments')


# --------------------------------------------------
# EDIT DEPARTMENT
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def edit_department(request, id):

    department = get_object_or_404(Department, id=id)

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()

        if not name:
            messages.error(request, 'Department name cannot be empty.')

        elif Department.objects.filter(
            name__iexact=name
        ).exclude(id=department.id).exists():

            messages.error(request, 'This department already exists.')

        else:

            department.name = name
            department.description = description
            department.save()

            messages.success(
                request,
                'Department updated successfully.'
            )

    return redirect('manage_departments')


# --------------------------------------------------
# DELETE DEPARTMENT
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def delete_department(request, id):

    if request.method == 'POST':

        department = get_object_or_404(Department, id=id)

        try:
            department.delete()

            messages.success(
                request,
                'Department deleted successfully.'
            )

        except ProtectedError:
            messages.error(
                request,
                'This department cannot be deleted because it is assigned to staff or notices.'
            )

    return redirect('manage_departments')


# --------------------------------------------------
# STAFF MANAGEMENT
# SUPER ADMIN ONLY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def manage_staff(request):

    staff_profiles = StaffProfile.objects.filter(
        role__in=['HOD', 'Coordinator']
    ).select_related(
        'user',
        'department'
    ).order_by('department__name', 'user__username')

    return render(request, 'notices/manage_staff.html', {
        'staff_profiles': staff_profiles,
        'staff_members': staff_profiles,
    })


# --------------------------------------------------
# ADD STAFF ACCOUNT
# SUPER ADMIN ONLY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def add_staff(request):

    departments = Department.objects.all().order_by('name')

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        role = request.POST.get('role', '').strip()
        department_id = request.POST.get('department', '').strip()
        password = request.POST.get('password', '')

        if not username or not password or not department_id:

            messages.error(
                request,
                'Username, password and department are required.'
            )

        elif role not in ['HOD', 'Coordinator']:

            messages.error(
                request,
                'Please select a valid staff role.'
            )

        elif User.objects.filter(username__iexact=username).exists():

            messages.error(
                request,
                'This username is already in use.'
            )

        elif email and User.objects.filter(email__iexact=email).exists():

            messages.error(
                request,
                'This email address is already in use.'
            )

        else:

            try:
                if email:
                    validate_email(email)

                department = Department.objects.get(id=department_id)

                temporary_user = User(
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    email=email
                )

                validate_password(password, temporary_user)

                with transaction.atomic():

                    user = User.objects.create_user(
                        username=username,
                        password=password,
                        first_name=first_name,
                        last_name=last_name,
                        email=email,
                        is_staff=True,
                        is_active=True
                    )

                    StaffProfile.objects.create(
                        user=user,
                        role=role,
                        department=department
                    )

                messages.success(
                    request,
                    'Staff account created successfully.'
                )

                return redirect('manage_staff')

            except ValidationError as error:

                messages.error(
                    request,
                    'Please correct the following: ' + ' '.join(error.messages)
                )

            except (Department.DoesNotExist, ValueError):

                messages.error(
                    request,
                    'Please select a valid department.'
                )

            except IntegrityError:

                messages.error(
                    request,
                    'The account could not be created because the username or email may already be in use.'
                )

    return render(request, 'notices/add_staff.html', {
        'departments': departments
    })


# --------------------------------------------------
# EDIT STAFF ACCOUNT
# SUPER ADMIN ONLY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def edit_staff(request, id):

    staff_profile = get_object_or_404(
        StaffProfile.objects.select_related('user'),
        id=id,
        role__in=['HOD', 'Coordinator']
    )

    user = staff_profile.user
    departments = Department.objects.all().order_by('name')

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        role = request.POST.get('role', '').strip()
        department_id = request.POST.get('department', '').strip()

        if not username or not department_id:

            messages.error(
                request,
                'Username and department are required.'
            )

        elif role not in ['HOD', 'Coordinator']:

            messages.error(
                request,
                'Please select a valid staff role.'
            )

        elif User.objects.filter(
            username__iexact=username
        ).exclude(id=user.id).exists():

            messages.error(
                request,
                'This username is already in use.'
            )

        elif email and User.objects.filter(
            email__iexact=email
        ).exclude(id=user.id).exists():

            messages.error(
                request,
                'This email address is already in use.'
            )

        else:

            try:
                if email:
                    validate_email(email)

                department = Department.objects.get(id=department_id)

                with transaction.atomic():

                    user.username = username
                    user.first_name = first_name
                    user.last_name = last_name
                    user.email = email
                    user.is_staff = True
                    user.save()

                    staff_profile.role = role
                    staff_profile.department = department
                    staff_profile.save()

                messages.success(
                    request,
                    'Staff account updated successfully.'
                )

                return redirect('manage_staff')

            except ValidationError as error:

                messages.error(
                    request,
                    'Please enter a valid email address. ' + ' '.join(error.messages)
                )

            except (Department.DoesNotExist, ValueError):

                messages.error(
                    request,
                    'Please select a valid department.'
                )

            except IntegrityError:

                messages.error(
                    request,
                    'The account could not be updated because the username or email may already be in use.'
                )

    return render(request, 'notices/edit_staff.html', {
        'staff_profile': staff_profile,
        'staff_user': user,
        'departments': departments
    })


# --------------------------------------------------
# RESET STAFF PASSWORD
# SUPER ADMIN ONLY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def reset_staff_password(request, id):

    staff_profile = get_object_or_404(
        StaffProfile.objects.select_related('user'),
        id=id,
        role__in=['HOD', 'Coordinator']
    )

    user = staff_profile.user

    if request.method == 'POST':

        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not password or not confirm_password:

            messages.error(
                request,
                'Both password fields are required.'
            )

        elif password != confirm_password:

            messages.error(
                request,
                'The passwords do not match.'
            )

        else:

            try:
                validate_password(password, user)

                user.set_password(password)
                user.save()

                messages.success(
                    request,
                    'Staff password reset successfully.'
                )

                return redirect('manage_staff')

            except ValidationError as error:

                messages.error(
                    request,
                    'Password error: ' + ' '.join(error.messages)
                )

    return render(request, 'notices/reset_staff_password.html', {
        'staff_profile': staff_profile
    })


# --------------------------------------------------
# ACTIVATE / DEACTIVATE STAFF ACCOUNT
# SUPER ADMIN ONLY
# --------------------------------------------------

@user_passes_test(is_super_admin, login_url='admin_login')
def toggle_staff_status(request, id):

    if request.method == 'POST':

        staff_profile = get_object_or_404(
            StaffProfile.objects.select_related('user'),
            id=id,
            role__in=['HOD', 'Coordinator']
        )

        user = staff_profile.user

        user.is_active = not user.is_active
        user.save(update_fields=['is_active'])

        if user.is_active:

            messages.success(
                request,
                'Staff account activated successfully.'
            )

        else:

            messages.success(
                request,
                'Staff account deactivated successfully.'
            )

    return redirect('manage_staff')