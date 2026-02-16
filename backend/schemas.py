from pydantic import BaseModel
from typing import Optional

class CodeRunRequest(BaseModel):
    code: str
    language: str
    room_id: str

class CodeRunResponse(BaseModel):
    output: str
    error: Optional[str] = None
    execution_time: float

class RoomCreate(BaseModel):
    language: str = "python"

class RoomResponse(BaseModel):
    id: str
    language: str
    code: str