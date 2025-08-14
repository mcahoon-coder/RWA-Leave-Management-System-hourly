from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectField, DateField, TextAreaField, FloatField, EmailField
from wtforms.validators import DataRequired, Email, Length, Optional, NumberRange

class LoginForm(FlaskForm):
    email = EmailField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log In")

class UserForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(max=120)])
    email = EmailField("Email", validators=[DataRequired(), Email()])
    role = SelectField("Role", choices=[("employee","Employee"), ("manager","Manager"), ("admin","Admin")], validators=[DataRequired()])
    annual_hours = FloatField("Annual Leave Balance (hours)", validators=[DataRequired(), NumberRange(min=0)])
    sick_hours = FloatField("Sick Leave Balance (hours)", validators=[DataRequired(), NumberRange(min=0)])
    password = PasswordField("Password (set/reset)", validators=[Optional()])
    submit = SubmitField("Save User")

class LeaveRequestForm(FlaskForm):
    leave_type = SelectField("Leave Type", choices=[("annual","Annual"), ("sick","Sick")], validators=[DataRequired()])
    start_date = DateField("Start Date", validators=[DataRequired()])
    end_date = DateField("End Date", validators=[DataRequired()])
    hours = FloatField("Hours Requested", validators=[DataRequired(), NumberRange(min=0.25)])
    reason = TextAreaField("Reason", validators=[Optional(), Length(max=1000)])
    submit = SubmitField("Submit Request")
