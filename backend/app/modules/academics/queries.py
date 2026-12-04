from app.modules.academics.models import AcademicYear, Classroom, Semester, Subject
from app.modules.auth.models import User


def record(row):
    return {
        c.name: getattr(row, c.name)
        for c in row.__table__.columns
        if c.name not in ("created_at", "updated_at")
    }


def assignment_output(db, row):
    room = db.get(Classroom, row.classroom_id)
    subject = db.get(Subject, row.subject_id)
    teacher = db.get(User, row.teacher_id)
    semester = db.get(Semester, row.semester_id)
    return {
        **record(row),
        "classroom_name": room.name,
        "subject_name": subject.name,
        "teacher_name": teacher.first_name + " " + teacher.last_name,
        "academic_year": db.get(AcademicYear, row.academic_year_id).name,
        "semester_number": semester.number,
    }
