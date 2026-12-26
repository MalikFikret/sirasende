import logging

from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.core.access import manager_required, staff_required
from apps.core.logging import mask_name

from .forms import LoginForm, ProfileForm, StaffForm
from .models import User

logger = logging.getLogger("sirasende.accounts")


class Login(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        user = form.get_user()
        logger.info("login ok: user_id=%s email=%s", user.pk, user.email or "-")
        return super().form_valid(form)

    def form_invalid(self, form):
        username = form.data.get("username", "")
        logger.warning("login failed: username=%s", mask_name(username))
        return super().form_invalid(form)


@staff_required
def account(request):
    """Own profile, password and account deletion."""
    # A fresh copy, so that invalid input never appears in the page header.
    user = User.objects.get(pk=request.user.pk)
    action = request.POST.get("action")
    profile = ProfileForm(request.POST if action == "profile" else None, instance=user)
    password = PasswordChangeForm(user, request.POST if action == "password" else None)
    if action == "profile" and profile.is_valid():
        profile.save()
        messages.success(request, _("Bilgileriniz kaydedildi."))
        return redirect("accounts:account")
    if action == "password" and password.is_valid():
        password.save()
        update_session_auth_hash(request, user)  # Keep this session logged in.
        messages.success(request, _("Parolanız değiştirildi."))
        return redirect("accounts:account")
    return render(request, "accounts/account.html", {"profile": profile, "password": password})


@staff_required
@require_POST
def delete_account(request):
    """Delete the own account for good, with one click.

    The user row is really removed. Orders and history rows stay for the
    statistics, but their link to the person becomes NULL.
    """
    user = User.objects.get(pk=request.user.pk)
    user_id = user.pk
    logout(request)
    user.delete()
    logger.info("account deleted by its owner: user_id=%s", user_id)
    messages.success(request, _("Hesabınız ve kişisel bilgileriniz silindi."))
    return redirect("accounts:login")


@manager_required
def staff_list(request):
    restaurant = request.user.restaurant
    form = StaffForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.restaurant = restaurant
        user.save()
        logger.info("account created: user_id=%s by user_id=%s", user.pk, request.user.pk)
        messages.success(request, _("Hesap oluşturuldu."))
        return redirect("accounts:staff")
    return render(request, "accounts/staff.html", {"form": form, "users": restaurant.users.all()})


@manager_required
@require_POST
def staff_toggle(request, pk):
    user = get_object_or_404(request.user.restaurant.users, pk=pk)
    if user == request.user:
        messages.error(request, _("Kendi hesabınızı buradan kapatamazsınız."))
    else:
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
    return redirect("accounts:staff")


@manager_required
def staff_password(request, pk):
    user = get_object_or_404(request.user.restaurant.users, pk=pk)
    form = SetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        if user == request.user:
            update_session_auth_hash(request, user)
        messages.success(request, _("Yeni parola kaydedildi."))
        return redirect("accounts:staff")
    return render(request, "accounts/staff_password.html", {"form": form, "member": user})
