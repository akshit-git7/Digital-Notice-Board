from django.db import models
from django.conf import settings


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, default='')

    def __str__(self):
        return self.name


class StaffProfile(models.Model):

    ROLE_CHOICES = [
        ('Super Admin', 'Super Admin'),
        ('HOD', 'HOD'),
        ('Coordinator', 'Coordinator'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='staff_profile'
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='Coordinator'
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='staff_members'
    )

    def __str__(self):
        return f'{self.user.username} - {self.role}'


class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True, default='')
    color = models.CharField(max_length=7, default='#2563eb')

    def __str__(self):
        return self.name


class Notice(models.Model):

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_notices'
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='notices',
        null=True,
        blank=True
    )

    title = models.CharField(max_length=200)
    description = models.TextField()

    category_ref = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='notices'
    )

    PRIORITY_CHOICES = [
        ('Normal', 'Normal'),
        ('Urgent', 'Urgent'),
    ]

    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='Normal'
    )

    published_date = models.DateTimeField(auto_now_add=True)

    expiry_date = models.DateTimeField(
        blank=True,
        null=True
    )

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-published_date']


class Attachment(models.Model):

    notice = models.ForeignKey(
        Notice,
        on_delete=models.CASCADE,
        related_name='attachments'
    )

    file = models.FileField(upload_to='notices/')

    def __str__(self):
        return self.file.name