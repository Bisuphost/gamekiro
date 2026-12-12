import re

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from forum.models import Post
from gamification.models import UserBadge
from reputation.models import KarmaScore

from . import google_oauth
from .forms import GoogleSignupConfirmForm, ProfileForm, ProfileGameForm, SignupForm
from .models import GoogleIdentity, ProfileGame
from .tasks import send_welcome_email

GOOGLE_PENDING_SIGNUP_SESSION_KEY = "google_pending_signup"
GOOGLE_PENDING_SIGNUP_MAX_AGE_SECONDS = 10 * 60


@login_required
def nav_stats(request):
    karma_score = (
        KarmaScore.objects.filter(user=request.user).values_list("score", flat=True).first() or 0
    )
    badge_count = UserBadge.objects.filter(user=request.user).count()
    return render(
        request,
        "accounts/_nav_stats.html",
        {"karma_score": karma_score, "badge_count": badge_count},
    )


def profile_detail(request, username):
    profile_user = get_object_or_404(User, username=username)
    is_following = (
        request.user.is_authenticated
        and profile_user.followers.filter(follower=request.user).exists()
    )
    return render(
        request,
        "accounts/profile_detail.html",
        {
            "profile_user": profile_user,
            "profile_games": profile_user.profile.profile_games.select_related("game"),
            "profile_game_form": ProfileGameForm() if request.user == profile_user else None,
            "post_count": Post.objects.filter(author=profile_user).count(),
            "is_following": is_following,
        },
    )


@login_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user.profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("accounts:profile-detail", username=request.user.username)
    return render(request, "accounts/profile_edit.html", {"form": form})


def followers(request, username):
    profile_user = get_object_or_404(User, username=username)
    users = User.objects.filter(following__following=profile_user).select_related("profile")
    context = {"profile_user": profile_user, "users": users, "list_type": "Followers"}
    if request.htmx:
        return render(request, "accounts/_user_list_body.html", context)
    return render(request, "accounts/user_list.html", context)


def following(request, username):
    profile_user = get_object_or_404(User, username=username)
    users = User.objects.filter(followers__follower=profile_user).select_related("profile")
    context = {"profile_user": profile_user, "users": users, "list_type": "Following"}
    if request.htmx:
        return render(request, "accounts/_user_list_body.html", context)
    return render(request, "accounts/user_list.html", context)


def _clean_next_url(request, next_url):
    if next_url and not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return ""
    return next_url


def _username_from_email(email):
    local_part = email.split("@", 1)[0].lower()
    base = re.sub(r"[^\w.+-]", "", local_part)[:150] or "player"
    username = base
    suffix = 2
    while User.objects.filter(username__iexact=username).exists():
        tail = str(suffix)
        username = f"{base[: 150 - len(tail)]}{tail}"
        suffix += 1
    return username


def _log_in(request, user, next_url, *, is_new_account):
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if is_new_account:
        request.session["onboarding_required"] = True
        if next_url:
            request.session["post_signup_next"] = next_url
        send_welcome_email.delay(user.pk)
        return redirect("accounts:profile-setup")
    return redirect(next_url) if next_url else redirect("core:home")


def signup(request):
    if request.user.is_authenticated:
        return redirect("core:home")

    next_url = _clean_next_url(request, request.POST.get("next") or request.GET.get("next") or "")

    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.profile.terms_accepted_at = timezone.now()
            user.profile.save(update_fields=["terms_accepted_at"])
            return _log_in(request, user, next_url, is_new_account=True)
    else:
        form = SignupForm()

    return render(request, "accounts/signup.html", {"form": form, "next": next_url})


def google_login(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    if not google_oauth.is_enabled():
        return redirect("login")
    next_url = _clean_next_url(request, request.GET.get("next") or "")
    return redirect(google_oauth.start(request, next_url))


def google_callback(request):
    if not google_oauth.is_enabled():
        return redirect("login")

    try:
        profile, next_url = google_oauth.finish(request)
    except google_oauth.GoogleOAuthError as exc:
        messages.error(request, str(exc))
        return redirect("login")

    if not profile.get("email_verified"):
        messages.error(
            request,
            "That Google account's email isn't verified. Verify it with Google, or sign in with "
            "a username and password instead.",
        )
        return redirect("login")

    sub = profile["sub"]
    email = profile["email"]

    identity = GoogleIdentity.objects.select_related("user").filter(google_sub=sub).first()
    if identity is not None:
        if identity.email != email:
            identity.email = email
            identity.save(update_fields=["email"])
        return _log_in(request, identity.user, next_url, is_new_account=False)

    matches = list(User.objects.filter(email__iexact=email)[:2])
    if len(matches) == 1:
        GoogleIdentity.objects.create(user=matches[0], google_sub=sub, email=email)
        messages.success(request, "Linked your Google account.")
        return _log_in(request, matches[0], next_url, is_new_account=False)
    if len(matches) > 1:
        messages.error(
            request,
            "Multiple GameKiro accounts use that email — log in with your username and "
            "password instead.",
        )
        return redirect("login")

    request.session[GOOGLE_PENDING_SIGNUP_SESSION_KEY] = {
        "profile": profile,
        "next": next_url,
        "ts": timezone.now().isoformat(),
    }
    return redirect("accounts:google-signup-confirm")


def google_signup_confirm(request):
    if request.user.is_authenticated:
        return redirect("core:home")

    pending = request.session.get(GOOGLE_PENDING_SIGNUP_SESSION_KEY)
    expired = True
    if pending:
        age = timezone.now() - timezone.datetime.fromisoformat(pending["ts"])
        expired = age.total_seconds() > GOOGLE_PENDING_SIGNUP_MAX_AGE_SECONDS
    if not pending or expired:
        request.session.pop(GOOGLE_PENDING_SIGNUP_SESSION_KEY, None)
        messages.info(request, "Your Google sign-in session expired — please try again.")
        return redirect("accounts:signup")

    profile = pending["profile"]
    next_url = pending["next"]

    if request.method == "POST":
        form = GoogleSignupConfirmForm(request.POST)
        if form.is_valid():
            email = profile["email"]
            user = User(
                username=_username_from_email(email),
                email=email,
                first_name=(profile.get("given_name") or "")[:150],
            )
            user.set_unusable_password()
            user.save()
            user.profile.terms_accepted_at = timezone.now()
            user.profile.save(update_fields=["terms_accepted_at"])
            GoogleIdentity.objects.create(user=user, google_sub=profile["sub"], email=email)
            del request.session[GOOGLE_PENDING_SIGNUP_SESSION_KEY]
            return _log_in(request, user, next_url, is_new_account=True)
    else:
        form = GoogleSignupConfirmForm()

    return render(
        request,
        "accounts/google_signup_confirm.html",
        {"form": form, "email": profile["email"], "next": next_url},
    )


@login_required
def profile_setup(request):
    def post_onboarding_redirect():
        next_url = request.session.pop("post_signup_next", None)
        return redirect(next_url) if next_url else redirect("core:home")

    if request.method == "POST":
        if "skip" in request.POST:
            request.session.pop("onboarding_required", None)
            messages.info(request, "You can finish your profile later from your account page.")
            return post_onboarding_redirect()

        form = ProfileForm(request.POST, request.FILES or None, instance=request.user.profile)
        if form.is_valid():
            form.save()
            request.session.pop("onboarding_required", None)
            messages.success(request, "Your profile is ready.")
            return post_onboarding_redirect()
    else:
        form = ProfileForm(instance=request.user.profile)

    return render(request, "accounts/profile_setup.html", {"form": form})


@login_required
@require_POST
def onboarding_dismiss(request):
    request.user.profile.onboarding_dismissed_at = timezone.now()
    request.user.profile.save(update_fields=["onboarding_dismissed_at"])
    if request.htmx:
        return HttpResponse("")
    return redirect("core:home")


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    profile_games = profile_user.profile.profile_games.select_related("game")
    is_following = (
        request.user.is_authenticated
        and profile_user.followers.filter(follower=request.user).exists()
    )
    # /u/<username>/ and /<username>/ render the same profile; point search
    # engines at the shorter one so the two don't compete as duplicate content.
    canonical_path = reverse("accounts:profile-detail", args=[username])
    return render(
        request,
        "accounts/profile.html",
        {
            "profile_user": profile_user,
            "profile_games": profile_games,
            "profile_game_form": ProfileGameForm() if request.user == profile_user else None,
            "post_count": Post.objects.filter(author=profile_user).count(),
            "is_following": is_following,
            "canonical_url": settings.SITE_URL.rstrip("/") + canonical_path,
        },
    )


@login_required
def profile_game_add(request):
    if request.method != "POST":
        return redirect("accounts:profile", username=request.user.username)
    form = ProfileGameForm(request.POST)
    if form.is_valid():
        ProfileGame.objects.update_or_create(
            profile=request.user.profile,
            game=form.cleaned_data["game"],
            defaults={"status": form.cleaned_data["status"]},
        )
        return redirect("accounts:profile", username=request.user.username)
    profile_games = request.user.profile.profile_games.select_related("game")
    return render(
        request,
        "accounts/profile.html",
        {
            "profile_user": request.user,
            "profile_games": profile_games,
            "profile_game_form": form,
            "post_count": Post.objects.filter(author=request.user).count(),
        },
        status=400,
    )


@login_required
def profile_game_update(request, pk):
    profile_game = get_object_or_404(ProfileGame, pk=pk, profile=request.user.profile)
    if request.method == "POST":
        form = ProfileGameForm(request.POST, instance=profile_game)
        if form.is_valid():
            form.save()
    return redirect("accounts:profile", username=request.user.username)


@login_required
def profile_game_remove(request, pk):
    profile_game = get_object_or_404(ProfileGame, pk=pk, profile=request.user.profile)
    if request.method == "POST":
        profile_game.delete()
    return redirect("accounts:profile", username=request.user.username)
