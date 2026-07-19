from django import forms
from django.contrib.auth.forms import AuthenticationForm
from apps.accounts.models import User

class UserLoginForm(AuthenticationForm):
    username = forms.CharField(label="Username", max_length=150)
    password = forms.CharField(label="Password", widget=forms.PasswordInput)

class UserForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput, required=False)
    profile_picture = forms.CharField(widget=forms.Textarea, required=False, help_text="Paste base64 image")

    class Meta:
        model = User
        fields = ["username", "full_name", "phone", "role", "outlet", "password", "profile_picture"]

    def save(self, commit=True):
        user = super().save(commit=False)
        password = self.cleaned_data.get("password")
        if password:
            user.set_password(password)
        if commit:
            user.save()
        return user
