from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password

from .services import GOALS, PLACE_CATEGORY_META, QUESTION_CATEGORIES, derive_usn_info


class LoginForm(forms.Form):
    usn = forms.CharField(max_length=10, strip=True)
    password = forms.CharField(widget=forms.PasswordInput, strip=False)

    def clean_usn(self):
        raw = (self.cleaned_data.get('usn') or '').strip().upper()
        info = derive_usn_info(raw)
        if not info:
            raise forms.ValidationError(
                'That doesn’t look like an MCE USN. Try the format 4MC24CS089.'
            )
        return info['usn']


class SignUpForm(forms.Form):
    usn = forms.CharField(max_length=10, strip=True)
    password = forms.CharField(widget=forms.PasswordInput, strip=False)
    name = forms.CharField(max_length=100, strip=True)
    town = forms.CharField(max_length=100, required=False, strip=True)
    goals = forms.MultipleChoiceField(
        choices=[(g, g) for g in GOALS],
        required=False,
    )

    def clean_usn(self):
        raw = (self.cleaned_data.get('usn') or '').strip().upper()
        info = derive_usn_info(raw)
        if not info:
            raise forms.ValidationError(
                'That doesn’t look like an MCE USN. Try the format 4MC24CS089.'
            )
        if User.objects.filter(username=info['usn']).exists():
            raise forms.ValidationError(
                'An account with this USN already exists. Log in instead.'
            )
        return info['usn']

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if not name:
            raise forms.ValidationError(
                'Enter your name so seniors know who they are talking to.'
            )
        return name

    def clean_password(self):
        pw = self.cleaned_data.get('password') or ''
        usn = (self.data.get('usn') or '').strip().upper()
        name = (self.data.get('name') or '').strip()
        temp_user = User(username=usn, first_name=name)
        validate_password(pw, user=temp_user)
        return pw


class ProfileUpdateForm(forms.Form):
    name = forms.CharField(max_length=100, strip=True)
    town = forms.CharField(max_length=100, required=False, strip=True)
    goals = forms.MultipleChoiceField(
        choices=[(g, g) for g in GOALS],
        required=False,
    )

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if not name:
            raise forms.ValidationError('Please enter your full name.')
        return name


class QuestionForm(forms.Form):
    cat = forms.ChoiceField(choices=list(QUESTION_CATEGORIES.items()))
    title = forms.CharField(max_length=200, strip=True)
    body = forms.CharField(max_length=2000, strip=True)
    anon = forms.BooleanField(required=False)


class AnswerForm(forms.Form):
    t = forms.CharField(max_length=2000, strip=True)


class StudyGroupForm(forms.Form):
    title = forms.CharField(max_length=120, strip=True)
    sub = forms.CharField(max_length=120, strip=True)
    when = forms.CharField(max_length=120, strip=True)


class MessageForm(forms.Form):
    body = forms.CharField(max_length=500, strip=True)


class AdminPlaceForm(forms.Form):
    category = forms.ChoiceField(choices=[(k, v[1]) for k, v in PLACE_CATEGORY_META.items()])
    title = forms.CharField(max_length=150, strip=True)
    neighborhood = forms.CharField(max_length=150, strip=True)
    tariff = forms.CharField(max_length=100, strip=True)
    description = forms.CharField(max_length=1000, strip=True)
    tip = forms.CharField(max_length=1000, strip=True)
    contact = forms.CharField(max_length=80, strip=True)
    latitude = forms.FloatField(min_value=-90.0, max_value=90.0)
    longitude = forms.FloatField(min_value=-180.0, max_value=180.0)


class AdminEventForm(forms.Form):
    title = forms.CharField(max_length=150, strip=True)
    when_text = forms.CharField(max_length=120, strip=True)
    where = forms.CharField(max_length=150, strip=True)
