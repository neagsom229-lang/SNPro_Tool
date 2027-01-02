from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo, Regexp, ValidationError
from flask_babel import lazy_gettext as _l

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


def validate_strong_password(form, field):
    password = field.data
    if not password:
        return
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_symbol = any(not c.isalnum() for c in password)

    if not (has_upper and has_lower and has_digit and has_symbol):
        raise ValidationError(
            _l("Password must contain at least one uppercase letter, one lowercase letter, one number, and one special character.")
        )


class RegisterForm(FlaskForm):
    username = StringField(
        _l("Username"),
        validators=[
            DataRequired(),
            Length(min=3, max=64),
            Regexp(r'^[A-Za-z0-9_-]+$',
                   message=_l("Letters, numbers, underscores, and hyphens only.")),
        ]
    )
    full_name = StringField(_l("Full Name"), validators=[Length(max=120)])
    email = StringField(_l("Email"), validators=[DataRequired(), Email(), Length(max=150)])
    password = PasswordField(
        _l("Password"),
        validators=[
            DataRequired(),
            Length(min=MIN_PASSWORD_LENGTH, max=MAX_PASSWORD_LENGTH,
                   message=_l("Password must be at least %(num)s characters.", num=MIN_PASSWORD_LENGTH)),
            validate_strong_password,
        ]
    )
    confirm = PasswordField(
        _l("Confirm Password"),
        validators=[DataRequired(), EqualTo("password", message=_l("Passwords must match"))]
    )
    submit = SubmitField(_l("Create Account"))


class LoginForm(FlaskForm):
    username = StringField(_l("Username or Email"), validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField(_l("Remember me"))
    submit = SubmitField(_l("Sign In"))


class ForgotPasswordForm(FlaskForm):
    email = StringField(_l("Email Address"), validators=[DataRequired(), Email(), Length(max=150)])
    submit = SubmitField(_l("Send Reset Link"))


class ResetPasswordForm(FlaskForm):
    password = PasswordField(
        _l("New Password"),
        validators=[
            DataRequired(),
            Length(min=MIN_PASSWORD_LENGTH, max=MAX_PASSWORD_LENGTH,
                   message=f"Password must be at least {MIN_PASSWORD_LENGTH} characters."),
            validate_strong_password,
        ]
    )
    confirm = PasswordField(
        _l("Confirm New Password"),
        validators=[DataRequired(), EqualTo("password", message="Passwords must match")]
    )
    submit = SubmitField(_l("Reset Password"))


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField(_l("Current Password"), validators=[DataRequired()])
    new_password = PasswordField(
        "New Password",
        validators=[
            DataRequired(),
            Length(min=MIN_PASSWORD_LENGTH, max=MAX_PASSWORD_LENGTH,
                   message=f"Password must be at least {MIN_PASSWORD_LENGTH} characters."),
            validate_strong_password,
        ]
    )
    confirm_new = PasswordField(
        "Confirm New Password",
        validators=[DataRequired(), EqualTo("new_password", message="Passwords must match")]
    )
    submit = SubmitField(_l("Update Password"))
