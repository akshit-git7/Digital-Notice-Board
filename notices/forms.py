from django import forms
from pathlib import Path

from .models import Notice, Department


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('widget', MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean

        if isinstance(data, (list, tuple)):
            return [
                single_file_clean(file, initial)
                for file in data
            ]

        if data:
            return [single_file_clean(data, initial)]

        return []


class NoticeForm(forms.ModelForm):

    department = forms.ModelChoiceField(
        queryset=Department.objects.all().order_by('name'),
        required=True,
        empty_label='Select Department'
    )

    expiry_date = forms.DateTimeField(
        required=True,
        input_formats=['%Y-%m-%dT%H:%M'],
        widget=forms.DateTimeInput(
            format='%Y-%m-%dT%H:%M',
            attrs={
                'type': 'datetime-local',
                'required': True
            }
        )
    )

    attachments = MultipleFileField(required=False)

    class Meta:
        model = Notice
        fields = [
            'title',
            'description',
            'department',
            'category_ref',
            'priority',
            'expiry_date',
        ]

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)

        super().__init__(*args, **kwargs)

        if self.user and self.user.is_authenticated:
            try:
                profile = self.user.staff_profile

                if profile.role != 'Super Admin':

                    self.fields['department'].widget = forms.HiddenInput()
                    self.fields['department'].required = False
                    self.fields['department'].initial = profile.department

            except AttributeError:
                pass

    def clean_department(self):
        department = self.cleaned_data.get('department')

        if self.user and self.user.is_authenticated:
            try:
                profile = self.user.staff_profile

                if profile.role != 'Super Admin':

                    if profile.department is None:
                        raise forms.ValidationError(
                            'Your staff account has no department assigned.'
                        )

                    return profile.department

            except AttributeError:
                raise forms.ValidationError(
                    'Your staff profile is not configured correctly.'
                )

        return department

    def clean_attachments(self):
        attachments = self.cleaned_data.get('attachments', [])

        allowed_extensions = [
            '.pdf',
            '.jpg',
            '.jpeg',
            '.png'
        ]

        for attachment in attachments:

            file_extension = Path(attachment.name).suffix.lower()

            if file_extension not in allowed_extensions:
                raise forms.ValidationError(
                    'Unsupported file type. Please upload PDF or images (JPG, JPEG, PNG).'
                )

        return attachments