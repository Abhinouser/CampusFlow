from django.db import models
from django.contrib.auth.models import User
from django.core.validators import FileExtensionValidator
from django.utils import timezone


class Classroom(models.Model):
    name = models.CharField(max_length=40, help_text="For example: Grade 8")
    section = models.CharField(max_length=20, blank=True)
    academic_year = models.CharField(max_length=20, default="2026-27")
    teacher = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="classrooms")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "section"]
        constraints = [models.UniqueConstraint(fields=["name", "section", "academic_year"], name="unique_class_section_year")]

    def __str__(self):
        return f"{self.name}{' - ' + self.section if self.section else ''}"


class Student(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        GRADUATED = "graduated", "Graduated"

    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30, blank=True)
    course = models.CharField(max_length=120, blank=True)
    year = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    gpa = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    bio = models.TextField(blank=True, help_text="Interests, goals, achievements, or other notes")
    enrolled_on = models.DateField(default=timezone.localdate)
    student_code = models.CharField(max_length=20, unique=True, blank=True, null=True)
    father_name = models.CharField(max_length=120, blank=True)
    address = models.TextField(blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=12, choices=[("female", "Female"), ("male", "Male"), ("other", "Other")], default="other")
    roll_number = models.CharField(max_length=30, blank=True)
    classroom = models.ForeignKey(Classroom, on_delete=models.SET_NULL, null=True, blank=True, related_name="students")
    photo = models.FileField(upload_to="student_photos/", blank=True, validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.student_code:
            self.student_code = f"STU{self.pk:05d}"
            type(self).objects.filter(pk=self.pk).update(student_code=self.student_code)

    @property
    def initials(self):
        return f"{self.first_name[:1]}{self.last_name[:1]}".upper()


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        ABSENT = "absent", "Absent"
        LEAVE = "leave", "Leave"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance_records")
    date = models.DateField()
    status = models.CharField(max_length=8, choices=Status.choices)
    marked_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["student__last_name", "student__first_name"]
        constraints = [
            models.UniqueConstraint(fields=["student", "date"], name="unique_student_attendance_per_day")
        ]
        indexes = [models.Index(fields=["date", "status"])]

    def __str__(self):
        return f"{self.student} · {self.date} · {self.get_status_display()}"


class Grade(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="grades")
    subject = models.CharField(max_length=120)
    assessment = models.CharField(max_length=120)
    score = models.DecimalField(max_digits=7, decimal_places=2)
    max_score = models.DecimalField(max_digits=7, decimal_places=2, default=100)
    passing_marks = models.DecimalField(max_digits=7, decimal_places=2, default=40)
    date = models.DateField()
    feedback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "student__last_name", "subject"]

    def __str__(self):
        return f"{self.student} · {self.subject} · {self.assessment}"

    @property
    def percentage(self):
        if not self.max_score:
            return 0
        return round(float(self.score / self.max_score * 100), 1)

    @property
    def letter_grade(self):
        percentage = self.percentage
        if percentage >= 90:
            return "A"
        if percentage >= 80:
            return "B"
        if percentage >= 70:
            return "C"
        if percentage >= 60:
            return "D"
        return "F"

    @property
    def is_passed(self):
        return self.score >= self.passing_marks


class Subject(models.Model):
    name = models.CharField(max_length=100)
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, null=True, blank=True, related_name="subjects")
    max_marks = models.DecimalField(max_digits=7, decimal_places=2, default=100)
    passing_marks = models.DecimalField(max_digits=7, decimal_places=2, default=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["name", "classroom"], name="unique_subject_per_class")]

    def __str__(self):
        return f"{self.name}{' · ' + str(self.classroom) if self.classroom_id else ''}"


class StudentFee(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="fee_accounts")
    total_fee = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def paid_amount(self):
        return self.payments.aggregate(total=models.Sum("amount"))["total"] or 0

    @property
    def pending_amount(self):
        return max(self.total_fee - self.paid_amount, 0)

    @property
    def payment_status(self):
        if self.paid_amount >= self.total_fee:
            return "Paid"
        if self.paid_amount > 0:
            return "Partial"
        return "Pending"

    def __str__(self):
        return f"{self.student} · Fee {self.pk} · {self.total_fee}"


class FeePayment(models.Model):
    fee_account = models.ForeignKey(StudentFee, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_on = models.DateField(default=timezone.localdate)
    method = models.CharField(max_length=40, blank=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-paid_on", "-pk"]


class TeacherProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="teacher_profile")
    phone = models.CharField(max_length=30, blank=True)
    title = models.CharField(max_length=80, default="Teacher")

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class ActivityLog(models.Model):
    actor = models.CharField(max_length=120, default="Teacher")
    action = models.CharField(max_length=80)
    detail = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action}: {self.detail}"
