"""
db_api.py – Single public interface for the Classroom AI backend.

Import this module everywhere instead of importing individual sub-modules
directly.  This keeps the rest of the application decoupled from internal
file organisation.

Quick-start example
-------------------
    from backend.db_api import (
        init_db, get_session,
        register_user, login,
        create_classroom, enroll_by_join_code,
        add_quiz_score, record_attendance, log_learning_activity,
    )

    init_db()

    with get_session() as s:
        teacher = register_user(s,
            username="ms_smith", email="smith@school.edu",
            password="Secure!99", full_name="Ms Smith", role="teacher",
        )
        room = create_classroom(s, teacher_id=teacher.id, name="Math 101")

    with get_session() as s:
        student = register_user(s,
            username="alice", email="alice@student.edu",
            password="P@ssw0rd1", full_name="Alice", role="student",
        )
        enroll_by_join_code(s, student_id=student.id, join_code=room.join_code)
"""

# -- database lifecycle --
from backend.database import init_db, drop_all_tables, get_session            # noqa: F401

# -- authentication --
from backend.auth import (                                                      # noqa: F401
    register_user,
    login,
    change_password,
    hash_password,
    verify_password,
)

# -- user CRUD --
from backend.crud_users import (                                                # noqa: F401
    get_user_by_id,
    get_user_by_username,
    get_user_by_email,
    list_users,
    update_user,
    deactivate_user,
    delete_user,
)

# -- classroom CRUD + enrollment --
from backend.crud_classrooms import (                                           # noqa: F401
    create_classroom,
    get_classroom_by_id,
    get_classroom_by_join_code,
    list_classrooms_by_teacher,
    list_classrooms_for_student,
    update_classroom,
    archive_classroom,
    delete_classroom,
    enroll_student,
    enroll_by_join_code,
    unenroll_student,
    list_students_in_classroom,
)

# -- quiz scores --
from backend.crud_records import (                                              # noqa: F401
    add_quiz_score,
    get_quiz_scores_for_student,
    get_quiz_scores_for_classroom,
    update_quiz_score,
    delete_quiz_score,
    # attendance
    record_attendance,
    get_attendance_for_student,
    get_attendance_for_classroom_on_date,
    delete_attendance,
    # learning history
    log_learning_activity,
    get_learning_history_for_student,
    get_learning_history_for_classroom,
    update_learning_activity,
    delete_learning_activity,
)

# -- enumerations (re-exported for convenience) --
from backend.models import Role, AttendanceStatus                               # noqa: F401
