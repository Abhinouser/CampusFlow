from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Classroom, FeePayment, Grade, Student, StudentFee, Subject, TeacherProfile


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ["first_name", "last_name", "father_name", "phone", "email", "address", "classroom", "roll_number", "date_of_birth", "gender", "course", "year", "status", "gpa", "enrolled_on", "bio", "photo"]
        labels = {"phone": "Mobile number", "classroom": "Class", "roll_number": "Roll number", "date_of_birth": "Date of birth", "enrolled_on": "Enrollment date"}
        widgets = {
            "enrolled_on": forms.DateInput(attrs={"type": "date"}),
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "bio": forms.Textarea(attrs={"rows": 4, "placeholder": "Interests, goals, achievements…"}),
            "address": forms.Textarea(attrs={"rows": 3}),
            "photo": forms.ClearableFileInput(),
            "gpa": forms.NumberInput(attrs={"min": "0", "max": "4", "step": "0.01"}),
            "year": forms.NumberInput(attrs={"min": "1", "max": "8"}),
        }

    def clean_gpa(self):
        value = self.cleaned_data["gpa"]
        if value < 0 or value > 4:
            raise forms.ValidationError("GPA must be between 0 and 4.")
        return value

    def clean_year(self):
        value = self.cleaned_data["year"]
        if value < 1 or value > 8:
            raise forms.ValidationError("Year must be between 1 and 8.")
        return value


class GradeForm(forms.ModelForm):
    class Meta:
        model = Grade
        fields = ["student", "subject", "assessment", "score", "max_score", "passing_marks", "date", "feedback"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "score": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
            "max_score": forms.NumberInput(attrs={"min": "0.01", "step": "0.01"}),
            "feedback": forms.Textarea(attrs={"rows": 3, "placeholder": "Optional feedback for this student"}),
        }

    def clean(self):
        data = super().clean()
        score, maximum = data.get("score"), data.get("max_score")
        if maximum is not None and maximum <= 0:
            self.add_error("max_score", "Maximum score must be greater than zero.")
        if score is not None and maximum is not None and score > maximum:
            self.add_error("score", "Score cannot be greater than the maximum score.")
        passing = data.get("passing_marks")
        if score is not None and score < 0:
            self.add_error("score", "Score cannot be negative.")
        if passing is not None and passing < 0:
            self.add_error("passing_marks", "Passing marks cannot be negative.")
        if passing is not None and maximum is not None and passing > maximum:
            self.add_error("passing_marks", "Passing marks cannot exceed the maximum score.")
        return data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        names = set(Subject.objects.values_list("name", flat=True))
        if self.instance and self.instance.pk:
            names.add(self.instance.subject)
        self.fields["subject"].widget = forms.Select(choices=[("", "Choose a subject")] + [(name, name) for name in sorted(names)])


class ClassroomForm(forms.ModelForm):
    class Meta:
        model = Classroom
        fields = ["name", "section", "academic_year", "teacher"]


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ["name", "classroom", "max_marks", "passing_marks"]

    def clean(self):
        data = super().clean()
        if data.get("max_marks") and data.get("passing_marks") and data["passing_marks"] > data["max_marks"]:
            self.add_error("passing_marks", "Passing marks cannot exceed maximum marks.")
        return data


class StudentFeeForm(forms.ModelForm):
    class Meta:
        model = StudentFee
        fields = ["student", "total_fee", "due_date"]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"})}

    def clean_total_fee(self):
        value = self.cleaned_data["total_fee"]
        if value <= 0:
            raise forms.ValidationError("Total fee must be greater than zero.")
        return value


class FeePaymentForm(forms.ModelForm):
    class Meta:
        model = FeePayment
        fields = ["fee_account", "amount", "paid_on", "method", "note"]
        widgets = {"paid_on": forms.DateInput(attrs={"type": "date"})}

    def clean(self):
        data = super().clean()
        account, amount = data.get("fee_account"), data.get("amount")
        if amount is not None and amount <= 0:
            self.add_error("amount", "Payment amount must be greater than zero.")
        if account and amount is not None and amount > account.pending_amount:
            self.add_error("amount", "Payment cannot exceed the pending amount.")
        return data


class TeacherRegistrationForm(UserCreationForm):
    email = forms.EmailField()
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")


class TeacherProfileForm(forms.ModelForm):
    class Meta:
        model = TeacherProfile
        fields = ["phone", "title"]


class TeacherNameForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]
