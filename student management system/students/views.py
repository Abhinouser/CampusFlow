import re
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
import calendar
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.db.models import Avg, Count
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from .forms import ClassroomForm, FeePaymentForm, GradeForm, StudentFeeForm, StudentForm, SubjectForm, TeacherNameForm, TeacherProfileForm, TeacherRegistrationForm
from .models import ActivityLog, Attendance, Classroom, FeePayment, Grade, Student, StudentFee, Subject, TeacherProfile
from .api import api_grades, api_student_detail, api_students, openapi_schema

# Small, offline concept map so everyday queries can find related student records.
CONCEPTS = {
    "computer science": ["computing", "software", "programming", "technology", "developer", "coding", "it"],
    "engineering": ["engineer", "mechanical", "electrical", "civil", "design", "technical"],
    "business": ["commerce", "management", "finance", "marketing", "entrepreneur", "economics"],
    "arts": ["design", "creative", "music", "writing", "visual", "humanities"],
    "science": ["research", "biology", "chemistry", "physics", "laboratory", "math"],
    "sports": ["athlete", "football", "basketball", "fitness", "team", "captain"],
    "leadership": ["leader", "president", "captain", "organize", "mentor", "volunteer"],
    "high achiever": ["excellent", "top", "honors", "scholarship", "dean", "outstanding"],
    "struggling": ["support", "help", "tutoring", "at risk", "improve", "assistance"],
}


def semantic_results(query, queryset=None):
    """Rank local student profiles using token overlap and a lightweight concept map."""
    if not query.strip():
        return list(queryset if queryset is not None else Student.objects.all()), False
    words = set(re.findall(r"[a-z0-9]+", query.lower()))
    expanded = set(words)
    for concept, related in CONCEPTS.items():
        group = set(re.findall(r"[a-z0-9]+", concept + " " + " ".join(related)))
        if words & group:
            expanded.update(group)
    students = queryset if queryset is not None else Student.objects.all()
    ranked = []
    for student in students:
        text = " ".join([student.first_name, student.last_name, student.email, student.course, student.get_status_display(), student.bio]).lower()
        tokens = set(re.findall(r"[a-z0-9]+", text))
        exact = len(words & tokens)
        related = len((expanded - words) & tokens)
        phrase = 2 if query.lower() in text else 0
        score = exact * 2 + related + phrase
        if score:
            ranked.append((score, student))
    ranked.sort(key=lambda item: (-item[0], item[1].last_name.lower(), item[1].first_name.lower()))
    return [student for _, student in ranked], True


def dashboard(request):
    students = Student.objects.all()
    total = students.count()
    active = students.filter(status=Student.Status.ACTIVE).count()
    today = timezone.localdate()
    today_attendance = Attendance.objects.filter(date=today)
    present_today = today_attendance.filter(status=Attendance.Status.PRESENT).count()
    absent_today = today_attendance.filter(status=Attendance.Status.ABSENT).count()
    courses = Classroom.objects.annotate(count=Count("students")).order_by("-count", "name")[:5]
    recent = students.order_by("-created_at")[:5]
    by_status = {item["status"]: item["count"] for item in students.values("status").annotate(count=Count("id"))}
    total_classes = Classroom.objects.count()
    marked_today = today_attendance.count()
    return render(request, "students/dashboard.html", {
        "total": total, "active": active, "active_pct": round(active * 100 / total) if total else 0,
        "avg_gpa": students.aggregate(value=Avg("gpa"))["value"] or 0,
        "course_count": students.exclude(course="").values("course").distinct().count(), "courses": courses, "recent": recent,
        "status_counts": by_status, "present_today": present_today, "absent_today": absent_today,
        "attendance_pct": round(present_today * 100 / marked_today) if marked_today else 0,
        "attendance_taken": today_attendance.count(),
        "total_classes": total_classes, "recent_activities": ActivityLog.objects.all()[:6],
    })


def attendance_register(request):
    class_id = request.POST.get("class_id") if request.method == "POST" else request.GET.get("class_id", "")
    classroom = Classroom.objects.filter(pk=class_id).first() if class_id else None
    if class_id and classroom is None:
        return HttpResponseBadRequest("Choose a valid class.")
    students = Student.objects.filter(classroom=classroom) if classroom else Student.objects.all()
    selected_date = timezone.localdate()
    date_value = request.POST.get("date") if request.method == "POST" else request.GET.get("date")
    if date_value:
        try:
            selected_date = date.fromisoformat(date_value)
        except ValueError:
            return HttpResponseBadRequest("Please provide a valid date in YYYY-MM-DD format.")

    records = {
        record.student_id: record.status
        for record in Attendance.objects.filter(date=selected_date, student__in=students)
    }
    if request.method == "POST":
        for student in students:
            status = request.POST.get(f"attendance_{student.pk}")
            if status not in Attendance.Status.values:
                continue
            Attendance.objects.update_or_create(
                student=student, date=selected_date, defaults={"status": status}
            )
        log_activity(request, "Attendance saved", f"{classroom or 'All classes'} · {selected_date.isoformat()}")
        messages.success(request, f"Attendance saved for {selected_date.isoformat()}.")
        query = f"date={selected_date.isoformat()}"
        if class_id:
            query += f"&class_id={class_id}"
        return redirect(f"{request.path}?{query}")

    roster = [{"student": student, "status": records.get(student.pk, "")} for student in students]
    present_count = sum(1 for status in records.values() if status == Attendance.Status.PRESENT)
    absent_count = sum(1 for status in records.values() if status == Attendance.Status.ABSENT)
    leave_count = sum(1 for status in records.values() if status == Attendance.Status.LEAVE)
    return render(request, "students/attendance.html", {
        "roster": roster, "selected_date": selected_date,
        "present_count": present_count, "absent_count": absent_count, "leave_count": leave_count,
        "unmarked_count": max(students.count() - len(records), 0),
        "total": students.count(),
        "classrooms": Classroom.objects.all(), "selected_class": str(class_id),
    })


def grade_register(request):
    form = GradeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        grade = form.save()
        messages.success(request, f"Grade saved for {grade.student}.")
        log_activity(request, "Grade entered", f"{grade.student} · {grade.subject} · {grade.letter_grade}")
        return redirect("grades")
    grades = Grade.objects.select_related("student")[:50]
    average = sum(grade.percentage for grade in grades) / len(grades) if grades else 0
    return render(request, "students/grades.html", {
        "form": form, "grades": grades, "average": round(average, 1),
        "grade_count": Grade.objects.count(), "student_count": Student.objects.count(),
    })


def monthly_attendance(request):
    data = _report_data(request)
    data["kind"] = "attendance_monthly"
    return render(request, "students/attendance_monthly.html", data)


def swagger_docs(request):
    return render(request, "students/docs.html")


def student_list(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    course = request.GET.get("course", "")
    class_id = request.GET.get("class_id", "")
    base = Student.objects.all()
    if status:
        base = base.filter(status=status)
    if course:
        base = base.filter(course=course)
    if class_id:
        base = base.filter(classroom_id=class_id)
    base = base.select_related("classroom")
    results, searched = semantic_results(query, base)
    return render(request, "students/list.html", {
        "students": results, "query": query, "searched": searched, "status_filter": status,
        "course_filter": course, "class_filter": class_id, "classrooms": Classroom.objects.all(),
        "courses": Student.objects.values_list("course", flat=True).distinct().order_by("course"),
        "statuses": Student.Status.choices,
    })


def student_create(request):
    form = StudentForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        student = form.save()
        messages.success(request, f"{student} was added to your student directory.")
        log_activity(request, "Student added", str(student))
        return redirect("student_detail", pk=student.pk)
    return render(request, "students/form.html", {"form": form, "title": "Add student", "eyebrow": "STUDENT DIRECTORY"})


def student_detail(request, pk):
    student = get_object_or_404(Student.objects.select_related("classroom"), pk=pk)
    return render(request, "students/detail.html", {
        "student": student, "grades": student.grades.all()[:6],
        "attendance": student.attendance_records.order_by("-date")[:10],
    })


def student_update(request, pk):
    student = get_object_or_404(Student, pk=pk)
    form = StudentForm(request.POST or None, request.FILES or None, instance=student)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{student}’s profile was updated.")
        log_activity(request, "Student updated", str(student))
        return redirect("student_detail", pk=student.pk)
    return render(request, "students/form.html", {"form": form, "student": student, "title": "Edit student", "eyebrow": "STUDENT DIRECTORY"})


def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == "POST":
        name = str(student)
        student.delete()
        messages.success(request, f"{name} was removed from the directory.")
        log_activity(request, "Student removed", name)
        return redirect("student_list")
    return render(request, "students/delete.html", {"student": student})


def log_activity(request, action, detail):
    actor = request.user.get_full_name() if request.user.is_authenticated else "Teacher"
    ActivityLog.objects.create(actor=actor or "Teacher", action=action, detail=str(detail)[:240])


def class_list(request):
    classrooms = Classroom.objects.annotate(student_count=Count("students"))
    return render(request, "students/classes.html", {"classrooms": classrooms})


def class_create(request):
    form = ClassroomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        classroom = form.save()
        log_activity(request, "Class created", str(classroom))
        messages.success(request, f"{classroom} was created.")
        return redirect("class_list")
    return render(request, "students/class_form.html", {"form": form, "title": "Add class"})


def class_update(request, pk):
    classroom = get_object_or_404(Classroom, pk=pk)
    form = ClassroomForm(request.POST or None, instance=classroom)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_activity(request, "Class updated", str(classroom))
        messages.success(request, f"{classroom} was updated.")
        return redirect("class_list")
    return render(request, "students/class_form.html", {"form": form, "title": "Edit class"})


def class_delete(request, pk):
    classroom = get_object_or_404(Classroom, pk=pk)
    if request.method == "POST":
        name = str(classroom)
        classroom.delete()
        log_activity(request, "Class removed", name)
        messages.success(request, f"{name} was removed. Its students stay in the directory.")
        return redirect("class_list")
    return render(request, "students/confirm_delete.html", {"object": classroom, "return_url": "class_list"})


def subject_list(request):
    form = SubjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        subject = form.save()
        log_activity(request, "Subject added", str(subject))
        messages.success(request, f"{subject.name} was added.")
        return redirect("subject_list")
    return render(request, "students/subjects.html", {"form": form, "subjects": Subject.objects.select_related("classroom")})


def subject_delete(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    if request.method == "POST":
        name = subject.name
        subject.delete()
        log_activity(request, "Subject removed", name)
        messages.success(request, f"{name} was removed from the subject list.")
        return redirect("subject_list")
    return render(request, "students/confirm_delete.html", {"object": subject, "return_url": "subject_list"})


def grade_update(request, pk):
    grade = get_object_or_404(Grade, pk=pk)
    form = GradeForm(request.POST or None, instance=grade)
    if request.method == "POST" and form.is_valid():
        grade = form.save()
        log_activity(request, "Grade updated", f"{grade.student} · {grade.subject}")
        messages.success(request, "Grade updated.")
        return redirect("grades")
    return render(request, "students/grade_edit.html", {"form": form, "grade": grade})


def grade_delete(request, pk):
    grade = get_object_or_404(Grade, pk=pk)
    if request.method == "POST":
        detail = f"{grade.student} · {grade.subject} · {grade.assessment}"
        grade.delete()
        log_activity(request, "Grade removed", detail)
        messages.success(request, "Grade removed.")
        return redirect("grades")
    return render(request, "students/confirm_delete.html", {"object": grade, "return_url": "grades"})


def fee_management(request):
    action = request.POST.get("action") if request.method == "POST" else ""
    fee_form = StudentFeeForm(request.POST if action == "fee" else None, prefix="fee")
    payment_form = FeePaymentForm(request.POST if action == "payment" else None, prefix="payment")
    if request.method == "POST" and action == "fee" and fee_form.is_valid():
        account = fee_form.save()
        log_activity(request, "Fee assigned", f"{account.student} · {account.total_fee}")
        messages.success(request, f"Fee assigned to {account.student}.")
        return redirect("fees")
    if request.method == "POST" and action == "payment" and payment_form.is_valid():
        payment = payment_form.save()
        log_activity(request, "Fee payment received", f"{payment.fee_account.student} · {payment.amount}")
        messages.success(request, "Payment recorded.")
        return redirect("fees")
    accounts = StudentFee.objects.select_related("student").prefetch_related("payments")
    payments = FeePayment.objects.select_related("fee_account__student")[:50]
    return render(request, "students/fees.html", {
        "fee_form": fee_form, "payment_form": payment_form, "accounts": accounts,
        "payments": payments, "pending_total": sum(account.pending_amount for account in accounts),
    })


def _report_data(request):
    kind = request.GET.get("kind", "students")
    class_id = request.GET.get("class_id", "")
    selected_class = Classroom.objects.filter(pk=class_id).first() if class_id else None
    students = Student.objects.select_related("classroom").all()
    if selected_class:
        students = students.filter(classroom=selected_class)
    headers, rows = [], []
    title = "All Students Report" if not selected_class else f"{selected_class} Student Report"
    if kind == "students":
        headers = ["Student ID", "Name", "Father's Name", "Mobile", "Email", "Address", "Class", "Roll No.", "Date of Birth", "Gender"]
        rows = [[s.student_code, str(s), s.father_name, s.phone, s.email, s.address, str(s.classroom or ""), s.roll_number, s.date_of_birth or "", s.get_gender_display()] for s in students]
    elif kind == "attendance_daily":
        try:
            selected_date = date.fromisoformat(request.GET.get("date", timezone.localdate().isoformat()))
        except ValueError:
            selected_date = timezone.localdate()
        title = f"Daily Attendance · {selected_date.isoformat()}"
        headers = ["Student ID", "Student", "Class", "Roll No.", "Status"]
        marks = {a.student_id: a.get_status_display() for a in Attendance.objects.filter(date=selected_date, student__in=students)}
        rows = [[s.student_code, str(s), str(s.classroom or ""), s.roll_number, marks.get(s.pk, "Not marked")] for s in students]
    elif kind == "attendance_monthly":
        month_value = request.GET.get("month", timezone.localdate().strftime("%Y-%m"))
        try:
            year, month = map(int, month_value.split("-"))
            start = date(year, month, 1)
        except (ValueError, TypeError):
            start = timezone.localdate().replace(day=1)
            month_value = start.strftime("%Y-%m")
        end = date(start.year, start.month, calendar.monthrange(start.year, start.month)[1])
        title = f"Monthly Attendance · {start.strftime('%B %Y')}"
        headers = ["Student ID", "Student", "Class", "Present", "Absent", "Leave", "Attendance %"]
        attendance = Attendance.objects.filter(date__range=(start, end), student__in=students).values("student_id", "status").annotate(count=Count("id"))
        counts = {}
        for item in attendance:
            counts.setdefault(item["student_id"], {})[item["status"]] = item["count"]
        for student in students:
            state = counts.get(student.pk, {})
            present, absent, leave = state.get("present", 0), state.get("absent", 0), state.get("leave", 0)
            denominator = present + absent
            pct = round(present * 100 / denominator, 1) if denominator else 0
            rows.append([student.student_code, str(student), str(student.classroom or ""), present, absent, leave, f"{pct}%"])
    elif kind == "marks":
        title = "Subject-wise Marks Report"
        headers = ["Student ID", "Student", "Class", "Subject", "Assessment", "Score", "Maximum", "Percentage", "Pass/Fail", "Date"]
        grades = Grade.objects.select_related("student__classroom").filter(student__in=students)
        rows = [[g.student.student_code, str(g.student), str(g.student.classroom or ""), g.subject, g.assessment, g.score, g.max_score, f"{g.percentage}%", "Pass" if g.is_passed else "Fail", g.date] for g in grades]
    elif kind == "performance":
        title = "Student Performance Report"
        headers = ["Student ID", "Student", "Class", "Assessments", "Average %", "Result"]
        for student in students:
            marks = list(student.grades.all())
            if marks:
                avg = round(sum(g.percentage for g in marks) / len(marks), 1)
                rows.append([student.student_code, str(student), str(student.classroom or ""), len(marks), f"{avg}%", "Pass" if all(g.is_passed for g in marks) else "Needs support"])
    return {
        "kind": kind, "title": title, "headers": headers, "rows": rows,
        "classrooms": Classroom.objects.all(), "class_id": class_id, "selected_class": selected_class,
        "selected_date": request.GET.get("date", timezone.localdate().isoformat()),
        "selected_month": request.GET.get("month", timezone.localdate().strftime("%Y-%m")),
        "report_types": [
            ("students", "All students"), ("attendance_daily", "Daily attendance"),
            ("attendance_monthly", "Monthly attendance"), ("marks", "Marks report"),
            ("performance", "Student performance"),
        ],
    }


def reports(request):
    data = _report_data(request)
    return render(request, "students/reports.html", data)


def export_report(request):
    data = _report_data(request)
    export_format = request.GET.get("format", "xlsx").lower()
    if export_format == "xlsx":
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = data["kind"][:31]
        sheet.append(data["headers"])
        for row in data["rows"]:
            sheet.append([str(value) if isinstance(value, date) else value for value in row])
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            width = min(max(max(len(str(cell.value or "")) for cell in column) + 2, 12), 36)
            sheet.column_dimensions[column[0].column_letter].width = width
        output = BytesIO()
        workbook.save(output)
        response = HttpResponse(output.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = 'attachment; filename="campusflow-report.xlsx"'
        return response
    if export_format == "pdf":
        output = BytesIO()
        document = SimpleDocTemplate(output, pagesize=landscape(letter), title=data["title"])
        styles = getSampleStyleSheet()
        table_rows = [[Paragraph(str(value), styles["BodyText"]) for value in data["headers"]]]
        table_rows += [[Paragraph(str(value), styles["BodyText"]) for value in row] for row in data["rows"]]
        table = Table(table_rows, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7162d9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#e6e3f0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f6fb")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        document.build([Paragraph(data["title"], styles["Title"]), Spacer(1, 14), table])
        response = HttpResponse(output.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="campusflow-report.pdf"'
        return response
    return HttpResponseBadRequest("Choose xlsx or pdf.")


def teacher_register(request):
    form = TeacherRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        TeacherProfile.objects.create(user=user)
        login(request, user)
        messages.success(request, "Your teacher account is ready.")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


def teacher_login(request):
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect("dashboard")
    return render(request, "registration/login.html", {"form": form})


def teacher_logout(request):
    if request.method == "POST":
        logout(request)
        return redirect("login")
    return HttpResponseBadRequest("Please sign out using the form button.")


def teacher_profile(request):
    profile, _ = TeacherProfile.objects.get_or_create(user=request.user)
    user_form = TeacherNameForm(request.POST or None, instance=request.user, prefix="user")
    profile_form = TeacherProfileForm(request.POST or None, instance=profile, prefix="profile")
    if request.method == "POST" and user_form.is_valid() and profile_form.is_valid():
        user_form.save()
        profile_form.save()
        messages.success(request, "Teacher profile updated.")
        return redirect("teacher_profile")
    return render(request, "registration/profile.html", {"user_form": user_form, "profile_form": profile_form})


def teacher_password(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed.")
        return redirect("teacher_profile")
    return render(request, "registration/password.html", {"form": form})
