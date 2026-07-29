from pydantic import BaseModel
class StudentsCreate(BaseModel):
    name: str
    email: str
    course: str

class StudentUpdate(BaseModel):
    name: str
    email: str
    course: str

class StudentResponse(StudentsCreate):
    id: int

    class Config:
        from_attributes = True

class TeacherCreate(BaseModel):
    name: str
    email: str
    subject: str

class TeacherResponse(TeacherCreate):
    id: int
    class config:
        from_attributes= True


class AttendanceCreate(BaseModel):
    student_id: int
    date: str
    status: str

class AttendanceResponse(AttendanceCreate):
    id: int

    class Config:
        from_attributes = True