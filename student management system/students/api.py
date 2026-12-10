import json
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .forms import GradeForm, StudentForm
from .models import Grade, Student


def _body(request):
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _student_data(student):
    return {
        "id": student.pk, "first_name": student.first_name, "last_name": student.last_name,
        "email": student.email, "phone": student.phone, "course": student.course,
        "year": student.year, "status": student.status, "gpa": str(student.gpa),
        "bio": student.bio, "enrolled_on": student.enrolled_on.isoformat(),
    }


def _grade_data(grade):
    return {
        "id": grade.pk, "student": grade.student_id, "student_name": str(grade.student),
        "subject": grade.subject, "assessment": grade.assessment, "score": str(grade.score),
        "max_score": str(grade.max_score), "percentage": grade.percentage,
        "letter_grade": grade.letter_grade, "date": grade.date.isoformat(), "feedback": grade.feedback,
    }


def _method_not_allowed(allowed):
    response = JsonResponse({"detail": "Method not allowed."}, status=405)
    response["Allow"] = ", ".join(allowed)
    return response


@csrf_exempt
def api_students(request):
    if request.method == "GET":
        return JsonResponse([_student_data(student) for student in Student.objects.all()], safe=False)
    if request.method == "POST":
        payload = _body(request)
        if payload is None:
            return JsonResponse({"detail": "Request body must be a JSON object."}, status=400)
        form = StudentForm(payload)
        if not form.is_valid():
            return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
        return JsonResponse(_student_data(form.save()), status=201)
    return _method_not_allowed(["GET", "POST"])


@csrf_exempt
def api_student_detail(request, pk):
    student = Student.objects.filter(pk=pk).first()
    if student is None:
        return JsonResponse({"detail": "Student not found."}, status=404)
    if request.method == "GET":
        return JsonResponse(_student_data(student))
    if request.method == "PUT":
        payload = _body(request)
        if payload is None:
            return JsonResponse({"detail": "Request body must be a JSON object."}, status=400)
        form = StudentForm(payload, instance=student)
        if not form.is_valid():
            return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
        return JsonResponse(_student_data(form.save()))
    if request.method == "DELETE":
        student.delete()
        return HttpResponse(status=204)
    return _method_not_allowed(["GET", "PUT", "DELETE"])


@csrf_exempt
def api_grades(request):
    if request.method == "GET":
        grades = Grade.objects.select_related("student").all()
        return JsonResponse([_grade_data(grade) for grade in grades], safe=False)
    if request.method == "POST":
        payload = _body(request)
        if payload is None:
            return JsonResponse({"detail": "Request body must be a JSON object."}, status=400)
        form = GradeForm(payload)
        if not form.is_valid():
            return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
        return JsonResponse(_grade_data(form.save()), status=201)
    return _method_not_allowed(["GET", "POST"])


def openapi_schema(request):
    schema = {
        "openapi": "3.0.3",
        "info": {"title": "CampusFlow API", "version": "1.0.0", "description": "Local API for student records and grades."},
        "servers": [{"url": "/"}],
        "paths": {
            "/api/students/": {
                "get": {"summary": "List students", "responses": {"200": {"description": "Student list", "content": {"application/json": {"schema": {"type": "array", "items": {"$ref": "#/components/schemas/Student"}}}}}}},
                "post": {"summary": "Create student", "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/StudentInput"}}}}, "responses": {"201": {"description": "Student created"}, "400": {"description": "Validation errors"}}},
            },
            "/api/students/{id}/": {
                "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                "get": {"summary": "Get a student", "responses": {"200": {"description": "Student detail"}, "404": {"description": "Student not found"}}},
                "put": {"summary": "Update a student", "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/StudentInput"}}}}, "responses": {"200": {"description": "Student updated"}, "400": {"description": "Validation errors"}}},
                "delete": {"summary": "Delete a student", "responses": {"204": {"description": "Student deleted"}, "404": {"description": "Student not found"}}},
            },
            "/api/grades/": {
                "get": {"summary": "List grades", "responses": {"200": {"description": "Grade list", "content": {"application/json": {"schema": {"type": "array", "items": {"$ref": "#/components/schemas/Grade"}}}}}}},
                "post": {"summary": "Record a grade", "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/GradeInput"}}}}, "responses": {"201": {"description": "Grade recorded"}, "400": {"description": "Validation errors"}}},
            },
        },
        "components": {
            "schemas": {
                "StudentInput": {"type": "object", "required": ["first_name", "last_name", "email", "course", "year", "status", "gpa", "enrolled_on"], "properties": {
                    "first_name": {"type": "string"}, "last_name": {"type": "string"}, "email": {"type": "string", "format": "email"},
                    "phone": {"type": "string"}, "course": {"type": "string"}, "year": {"type": "integer", "minimum": 1, "maximum": 8},
                    "status": {"type": "string", "enum": ["active", "inactive", "graduated"]}, "gpa": {"type": "number", "minimum": 0, "maximum": 4},
                    "bio": {"type": "string"}, "enrolled_on": {"type": "string", "format": "date"},
                }},
                "Student": {"allOf": [{"$ref": "#/components/schemas/StudentInput"}, {"type": "object", "properties": {"id": {"type": "integer"}}}]},
                "GradeInput": {"type": "object", "required": ["student", "subject", "assessment", "score", "max_score", "date"], "properties": {
                    "student": {"type": "integer", "description": "Student ID"}, "subject": {"type": "string"},
                    "assessment": {"type": "string"}, "score": {"type": "number", "minimum": 0},
                    "max_score": {"type": "number", "exclusiveMinimum": 0}, "passing_marks": {"type": "number", "minimum": 0},
                    "date": {"type": "string", "format": "date"},
                    "feedback": {"type": "string"},
                }},
                "Grade": {"allOf": [{"$ref": "#/components/schemas/GradeInput"}, {"type": "object", "properties": {
                    "id": {"type": "integer"}, "student_name": {"type": "string"}, "percentage": {"type": "number"},
                    "letter_grade": {"type": "string"},
                }}]},
            }
        },
    }
    return JsonResponse(schema)
