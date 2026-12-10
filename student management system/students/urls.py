from django.contrib.auth.decorators import login_required
from django.urls import path
from . import views

secure = login_required

urlpatterns = [
    path("login/", views.teacher_login, name="login"),
    path("register/", views.teacher_register, name="register"),
    path("logout/", secure(views.teacher_logout), name="logout"),
    path("", secure(views.dashboard), name="dashboard"),
    path("students/", secure(views.student_list), name="student_list"),
    path("students/add/", secure(views.student_create), name="student_create"),
    path("students/<int:pk>/", secure(views.student_detail), name="student_detail"),
    path("students/<int:pk>/edit/", secure(views.student_update), name="student_update"),
    path("students/<int:pk>/delete/", secure(views.student_delete), name="student_delete"),
    path("classes/", secure(views.class_list), name="class_list"),
    path("classes/add/", secure(views.class_create), name="class_create"),
    path("classes/<int:pk>/edit/", secure(views.class_update), name="class_update"),
    path("classes/<int:pk>/delete/", secure(views.class_delete), name="class_delete"),
    path("subjects/", secure(views.subject_list), name="subject_list"),
    path("subjects/<int:pk>/delete/", secure(views.subject_delete), name="subject_delete"),
    path("attendance/", secure(views.attendance_register), name="attendance"),
    path("attendance/monthly/", secure(views.monthly_attendance), name="monthly_attendance"),
    path("grades/", secure(views.grade_register), name="grades"),
    path("grades/<int:pk>/edit/", secure(views.grade_update), name="grade_update"),
    path("grades/<int:pk>/delete/", secure(views.grade_delete), name="grade_delete"),
    path("fees/", secure(views.fee_management), name="fees"),
    path("reports/", secure(views.reports), name="reports"),
    path("reports/export/", secure(views.export_report), name="report_export"),
    path("teacher/profile/", secure(views.teacher_profile), name="teacher_profile"),
    path("teacher/password/", secure(views.teacher_password), name="teacher_password"),
    path("docs", secure(views.swagger_docs), name="swagger_docs"),
    path("openapi.json", secure(views.openapi_schema), name="openapi_schema"),
    path("api/students/", secure(views.api_students), name="api_students"),
    path("api/students/<int:pk>/", secure(views.api_student_detail), name="api_student_detail"),
    path("api/grades/", secure(views.api_grades), name="api_grades"),
]
