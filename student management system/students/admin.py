from django.contrib import admin
from .models import Attendance, Grade, Student

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "email", "course", "year", "status", "gpa")
    list_filter = ("status", "course", "year")
    search_fields = ("first_name", "last_name", "email", "course", "bio")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("student", "date", "status", "marked_at")
    list_filter = ("date", "status")
    search_fields = ("student__first_name", "student__last_name", "student__email")
    date_hierarchy = "date"


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("student", "subject", "assessment", "score", "max_score", "date")
    list_filter = ("subject", "date")
    search_fields = ("student__first_name", "student__last_name", "subject", "assessment")
