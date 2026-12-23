import random
from datetime import timedelta
from http import HTTPStatus

from allauth.account.models import EmailAddress

from django.shortcuts import redirect, render
from django.core.mail import send_mail
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.db import transaction
from django.views.decorators.cache import never_cache

from .models import SignupOTP, PasswordResetOTP
from user_panel.referrals.exceptions import (
    InvalidReferralCodeError,
    ReferralError,
)
from user_panel.referrals.services import (
    create_referral_for_signup,
    normalize_referral_code,
    resolve_referral_code,
)
from user_panel.user_profile.models import UserProfile

from .validators.signup_validator import (
    validate_full_name,
    validate_email,
    validate_password,
    validate_confirm_password,
    validate_terms,
)     

from .validators.login_validator import (
    validate_email as validate_login_email,
    validate_password as validate_login_password,
)

from .validators.password_validator import (
    validate_new_password,
    validate_confirm_password,
)

def _get_safe_next_url(request):
    """Return a same-host continuation URL or an empty string."""
    next_url = request.POST.get("next") or request.GET.get("next") or ""

    if not next_url:
        return ""

    if url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url

    return ""


def generate_signup_otp(email):
    """
    Generate, store, and send a new signup OTP.
    """

    otp = str(random.randint(100000, 999999))

    expires_at = (
        timezone.now() + timedelta(minutes=2)
    )

    SignupOTP.objects.filter(
        email=email,
        is_verified=False,
    ).delete()

    SignupOTP.objects.create(
        email=email,
        code=otp,
        expires_at=expires_at,
    )

    send_mail(
        subject="AURA | Email Verification",
        message=(
            f"Your AURA verification code is: {otp}\n\n"
            "This code will expire in 2 minutes."
        ),
        from_email=None,
        recipient_list=[email],
    )

def generate_password_reset_otp(email):
    """
    Generate, store, and send a new password reset OTP.
    """

    otp = str(random.randint(100000, 999999))

    expires_at = (
        timezone.now() + timedelta(minutes=2)
    )

    PasswordResetOTP.objects.filter(
        email=email,
    ).delete()

    PasswordResetOTP.objects.create(
        email=email,
        code=otp,
        expires_at=expires_at,
    )

    send_mail(
        subject="AURA | Password Reset",
        message=(
            f"Your AURA password reset code is: {otp}\n\n"
            "This code will expire in 2 minutes."
        ),
        from_email=None,
        recipient_list=[email],
    )






def signup_otp(request):
    """
    Display and process the signup OTP verification page.
    """

    if request.user.is_authenticated:
        return redirect("account_dashboard")

    signup_data = request.session.get("signup_data")

    if not signup_data:
        return redirect("user_auth:signup")

    email = signup_data["email"]

    otp_record = SignupOTP.objects.filter(
        email=email,
        is_verified=False,
    ).first()

    error = None

    if request.method == "POST":

        entered_otp = request.POST.get(
            "otp",
            "",
        ).strip()

        if not entered_otp:

            error = "Please enter the OTP."

        elif not entered_otp.isdigit():

            error = "OTP must contain only numbers."

        elif len(entered_otp) != 6:

            error = "OTP must contain exactly 6 digits."

        else:

            otp_record = SignupOTP.objects.filter(
                email=email,
                is_verified=False,
            ).first()

            if not otp_record:

                error = "OTP not found. Please request a new OTP."

            elif timezone.now() > otp_record.expires_at:

                error = "This OTP has expired. Please request a new OTP."

            elif entered_otp != otp_record.code:

                error = "Invalid OTP. Please enter the correct OTP."

            else:

                if User.objects.filter(
                    email__iexact=signup_data["email"]
                ).exists():

                    error = "An account with this email already exists."

                else:

                    try:
                        with transaction.atomic():

                            user = User.objects.create_user(
                                username=signup_data["email"],
                                email=signup_data["email"],
                                password=signup_data["password"],
                            )

                            UserProfile.objects.create(
                                user=user,
                                full_name=signup_data["full_name"],
                            )

                            EmailAddress.objects.create(
                                user=user,
                                email=user.email,
                                verified=True,
                                primary=True
                            )

                            create_referral_for_signup(
                                user,
                                signup_data.get("referral_code", ""),
                            )

                            otp_record.is_verified = True
                            otp_record.save()

                            otp_record.delete()

                    except (InvalidReferralCodeError, ReferralError) as exc:
                        error = str(exc)
                    else:
                        messages.success(
                            request,
                            "Your account has been successfully created. Please log in to continue.",
                        )

                        request.session.pop(
                            "signup_data",
                            None,
                        )

                        return redirect("user_auth:login")

    context = {
        "email": email,
        "error": error,
        "otp_expires_at": otp_record.expires_at if otp_record else None,
    }

    return render(
        request,
        "authentication/signup_otp.html",
        context,
        status=HTTPStatus.BAD_REQUEST if error else HTTPStatus.OK,
    )

def resend_signup_otp(request):
    """
    Generate and send a new OTP for signup email verification.
    """

    if request.user.is_authenticated:
        return redirect("account_dashboard")

    signup_data = request.session.get("signup_data")

    if not signup_data:
        return redirect("user_auth:signup")

    email = signup_data["email"]

    generate_signup_otp(email)

    messages.success(
        request,
        "A new verification code has been dispatched to your email address.",
    )

    return redirect("user_auth:signup_otp")





def signup(request):
    """
    Display and process the user signup page.
    """

    if request.user.is_authenticated:
        return redirect("account_dashboard")

    context = {
        "signup_data": {},
        "errors": {},
    }

    if request.method == "POST":

        signup_data = {
            "full_name": request.POST.get("full_name", "").strip(),
            "email": request.POST.get("email", "").strip().lower(),
            "password": request.POST.get("password", ""),
            "confirm_password": request.POST.get("confirm_password", ""),
            "referral_code": request.POST.get("referral_code", "").strip(),
            "terms": request.POST.get("terms"),
        }
        errors = {}

        full_name_error = validate_full_name(signup_data["full_name"])
        if full_name_error:
            errors["full_name"] = full_name_error

        email_error = validate_email(signup_data["email"])
        if email_error:
            errors["email"] = email_error

        password_error = validate_password(signup_data["password"])
        if password_error:
            errors["password"] = password_error

        confirm_password_error = validate_confirm_password(
            signup_data["password"],
            signup_data["confirm_password"],
        )

        if confirm_password_error:
            errors["confirm_password"] = confirm_password_error

        try:
            resolve_referral_code(
                signup_data["referral_code"],
                referred_email=signup_data["email"],
            )
        except InvalidReferralCodeError as exc:
            errors["referral_code"] = str(exc)

        terms_error = validate_terms(signup_data["terms"])
        if terms_error:
            errors["terms"] = terms_error

        if not errors:
            if User.objects.filter(
                email__iexact=signup_data["email"]
            ).exists():

                errors["email"] = "An account with this email already exists."

        

        if errors:

            context = {
                "signup_data": {
                    "full_name": signup_data["full_name"],
                    "email": signup_data["email"],
                    "referral_code": signup_data["referral_code"],
                    "terms": signup_data["terms"],
                },
                "errors": errors,
            }

            return render(
                request,
                "authentication/signup.html",
                context,
                status=HTTPStatus.BAD_REQUEST,
            )

        request.session["signup_data"] = {
            "full_name": signup_data["full_name"],
            "email": signup_data["email"],
            "password": signup_data["password"],
            "referral_code": normalize_referral_code(
                signup_data["referral_code"]
            ),
        }

        generate_signup_otp(
            signup_data["email"]
        )

        return redirect("user_auth:signup_otp")

                
    return render(request, "authentication/signup.html",context)


@never_cache
def login(request):
    """
    Display the user login page.

    """

    # Redirect authenticated users away from login
    if request.user.is_authenticated:
        return redirect("home")

    next_url = _get_safe_next_url(request)

    context = {
        "login_data": {},
        "errors": {},
        "next_url": next_url,
    }

    status_code = HTTPStatus.OK

    if request.method == "POST":

        login_data = {
            "email" : request.POST.get(
                "email",
                ""
            ).strip().lower(),

            "password" : request.POST.get(
                "password",
                "",
            )
        }

        errors = {}

        # =============================================
        # Validate Email
        # =============================================

        email_error = validate_login_email(
            login_data["email"]
        )

        if email_error:
            errors["email"] = email_error

        # =============================================
        # Validate Password
        # =============================================

        password_error = validate_login_password(
            login_data["password"]
        )

        if password_error:
            errors["password"] = password_error

        # =============================================
        # Authenticate User
        # =============================================

        if not errors:

            user = authenticate(
                request,
                username = login_data["email"],
                password = login_data["password"]
            )

            if user is None:

                errors["login"] = (
                    "Invalid email or password."
                )

                status_code = HTTPStatus.UNAUTHORIZED

            else:

                auth_login(
                    request,
                    user,
                )

                return redirect(next_url or "home")

        # =============================================
        # Return Login Page With Errors
        # =============================================

        context = {
            "login_data": {
                "email": login_data["email"],
            },

            "errors": errors,
            "next_url": next_url,
        }

        
    return render(
        request,
        "authentication/login.html",
        context,
        status=status_code,
    )

def forgot_password(request):
    """
    Display and process the forgot password email form.
    """

    context = {
        "email" : "",
        "error" : None,

    }

    if request.method == "POST":

        email = request.POST.get(
            "email",
            "",
        ).strip().lower()

        error = validate_email(email)

        if error:

            context = {
                "email" : email,
                "error" : error,
            }

            return render(
                request,
                "authentication/forgot_password.html",
                context,
                status=HTTPStatus.BAD_REQUEST,
            )

        user = User.objects.filter(
            email__iexact=email,
            is_active=True,
        ).first()

        # Block Google-only (OAuth) accounts from the password reset flow.
        # Django sets an unusable password for all social-auth-only accounts.
        if user is not None and not user.has_usable_password():
            return render(
                request,
                "authentication/forgot_password.html",
                {
                    "email": email,
                    "error": (
                        "This account uses Google Sign-In. "
                        "Please log in using the 'Continue with Google' button."
                    ),
                    "is_google_account": True,
                },
                status=HTTPStatus.BAD_REQUEST,
            )

        if user is not None:

            generate_password_reset_otp(email)

        request.session["password_reset_email"] = email

        messages.success(
            request,
            "If an account exists for this email, a verification code has been dispatched.",
        )

        return redirect("user_auth:forgot_password_otp")

    return render(
        request,
        "authentication/forgot_password.html",
        context,
    )

def forgot_password_otp(request):
    """
    Display and process the password reset OTP verification page.
    """

    email = request.session.get("password_reset_email")

    if not email:
        return redirect("user_auth:forgot_password")

    otp_record = PasswordResetOTP.objects.filter(
        email=email,
    ).first()

    error = None

    if request.method == "POST":

        entered_otp = request.POST.get(
            "otp",
            ""
        ).strip()

        if not entered_otp:

            error = "Please enter the OTP."

        elif not entered_otp.isdigit():

            error = "OTP must contain only numbers."

        elif len(entered_otp) != 6:

            error = "OTP must contain exactly 6 digits."

        else:

            otp_record = PasswordResetOTP.objects.filter(
                email=email,
            ).first()

            if not otp_record:

                error = "OTP not found. Please request a new OTP."

            elif timezone.now() > otp_record.expires_at:

                error = "This OTP has expired. Please request a new OTP."

            elif entered_otp != otp_record.code:

                error = "Invalid OTP. Please enter the correct OTP."


            else:

                otp_record.delete()

                request.session["password_reset_verified"] = True

                return redirect("user_auth:reset_password")

    context = {
        "email" : email,
        "error" : error,
        "otp_expires_at" : (
            otp_record.expires_at
            if otp_record
            else None
        ),
    }

    return render(
        request,
        "authentication/forgot_password_otp.html",
        context,
        status=HTTPStatus.BAD_REQUEST if error else HTTPStatus.OK,
    )

def reset_password(request):
    """
    Display and process the password reset page.
    """

    email = request.session.get("password_reset_email")
    otp_verified = request.session.get("password_reset_verified")

    # User must have a valid password-reset session.
    if not email or not otp_verified:
        return redirect("user_auth:forgot_password")

    context = {
        "errors" : {},
    }

    if request.method == "POST":

        password = request.POST.get(
            "password",
            "",
        )

        confirm_password = request.POST.get(
            "confirm_password",
            "",
        )

        errors = {}

        password_error = validate_new_password(password)

        if password_error:
            errors["password"] = password_error

        confirm_password_error = validate_confirm_password(
            password,
            confirm_password
        )

        if confirm_password_error:
            errors["confirm_password"] = confirm_password_error

        if errors:

            context = {
                "errors" : errors
            }

            return render(
                request,
                "authentication/reset_password.html",
                context,
                status=HTTPStatus.BAD_REQUEST,
            )

        user = User.objects.filter(
            email__iexact=email,
            is_active = True
        ).first()

        if not user:

            request.session.pop(
                "password_reset_email",
                None,
            )

            request.session.pop(
                "password_reset_verified",
                None,
            )

            messages.error(
                request,
                "We encountered an issue updating your password. Please try again.",
            )

            return redirect("user_auth:forgot_password")

        # Update password securely using Django's password hashing.
        user.set_password(password)
        user.save()

        # Clear password-reset session data.
        request.session.pop(
            "password_reset_email",
            None,
        )

        request.session.pop(
            "password_reset_verified",
            None,
        )

        messages.success(
            request,
            "Your password has been successfully updated. Please log in."
        )

        return redirect("user_auth:login")

    return render(
        request,
        "authentication/reset_password.html",
        context
    )



          



def resend_password_reset_otp(request):
    """
    Generate and send a new password reset OTP.

    If an unexpired OTP already exists, do NOT create a new one.
    Instruct the user to wait until the current OTP expires.
    """

    email = request.session.get("password_reset_email")

    if not email:
        return redirect("user_auth:forgot_password")

    user_exists = User.objects.filter(
        email__iexact=email,
        is_active=True,
    ).exists()

    if not user_exists:
        return redirect("user_auth:forgot_password")

    # ─── Throttle guard ───────────────────────────────────────────
    # If a PasswordResetOTP record exists and has NOT expired yet,
    # refuse to generate another one so we don't spam the user.
    existing_otp = PasswordResetOTP.objects.filter(
        email=email,
    ).first()

    if existing_otp and timezone.now() < existing_otp.expires_at:
        messages.warning(
            request,
            "A verification code was already dispatched to your email. "
            "Please wait until it expires before requesting a new one.",
        )
        return redirect("user_auth:forgot_password_otp")
    # ─────────────────────────────────────────────────────────────

    generate_password_reset_otp(email)

    messages.success(
        request,
        "A new verification code has been dispatched to your email address.",
    )

    return redirect("user_auth:forgot_password_otp")



    
@never_cache
def logout(request):
    """
    Log out the currently authenticated user.
    """

    auth_logout(request)

    messages.success(
        request,
        "You have been successfully logged out.",
    )

    return redirect("user_auth:login")