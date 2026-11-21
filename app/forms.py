from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import Length, EqualTo, Email, DataRequired, ValidationError
from app.models import User

# registration form
class RegisterForm(FlaskForm):

    # username vlidation
    def validate_username(self, username_to_check):

        # find first user object with mathcing username in db
        user = User.query.filter_by(username=username_to_check.data).first()

        # if we found one, username already taken
        if user:
            raise ValidationError('Username already in use')

    # email validation
    def validate_email_address(self, email_address_to_check):

            # find first user object with matching email_address in db
            email_address = User.query.filter_by(email_address=email_address_to_check.data).first()

            # if we found one, email already registered
            if email_address:
                raise ValidationError('Email address already in use')

    # fields and their validation constraints 
    username = StringField(label='Username:', validators=[Length(min=2, max=15), DataRequired()])
    email_address = StringField(label='Email Address:', validators=[Email(), DataRequired()])
    password1 = PasswordField(label='Password:', validators=[Length(min=6), DataRequired()])
    password2 = PasswordField(label='Confirm Password:', validators=[EqualTo('password1'), DataRequired()])
    submit = SubmitField(label='Create Account')

# login form
class LoginForm(FlaskForm):

    # fields and their validation constraints
    username = StringField(label='Username:', validators=[DataRequired()])
    password = PasswordField(label='Password:', validators=[DataRequired()])
    submit = SubmitField(label='Sign In')