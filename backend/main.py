from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
# Убираем неиспользуемый импорт Session
from typing import Dict, Set, List  # Добавляем List
import json
import asyncio

from database import SessionLocal, engine
from models import Base, Room, CodeRun
from schemas import CodeRunRequest, CodeRunResponse, RoomCreate, RoomResponse
from code_runner import CodeRunner

# Создаем таблицы в БД
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Interview Platform")

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключаем статические файлы - исправляем путь
import os
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/static", StaticFiles(directory=frontend_path), name="static")
templates = Jinja2Templates(directory=frontend_path)

# Хранилище активных WebSocket соединений
# room_id -> {websocket: username}
active_connections: Dict[str, Dict[WebSocket, str]] = {}

# Хранилище для редактора кода
room_code: Dict[str, str] = {}

# Инициализируем раннер кода
code_runner = CodeRunner()

# API endpoints
@app.get("/", response_class=HTMLResponse)
async def get_index(request: Request):
    """Главная страница"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/room/{room_id}", response_class=HTMLResponse)
async def get_room(request: Request, room_id: str):
    """Страница комнаты"""
    return templates.TemplateResponse(
        "room.html", 
        {"request": request, "room_id": room_id}
    )

@app.post("/api/rooms", response_model=RoomResponse)
async def create_room(room_data: RoomCreate):
    """Создание новой комнаты"""
    db = SessionLocal()
    room = Room(language=room_data.language)
    db.add(room)
    db.commit()
    db.refresh(room)
    db.close()
    
    room_code[room.id] = room.code
    return RoomResponse(id=room.id, language=room.language, code=room.code)

@app.get("/api/rooms/{room_id}", response_model=RoomResponse)
async def get_room_info(room_id: str):
    """Получение информации о комнате"""
    db = SessionLocal()
    room = db.query(Room).filter(Room.id == room_id).first()
    db.close()
    
    if not room:
        raise HTTPException(status_code=404, detail="Комната не найдена")
    
    return RoomResponse(id=room.id, language=room.language, code=room.code)

@app.post("/api/run", response_model=CodeRunResponse)
async def run_code(request: CodeRunRequest):
    """Запуск кода"""
    output, exec_time, error = code_runner.run_code(request.code, request.language)
    
    # Сохраняем результат в БД
    db = SessionLocal()
    code_run = CodeRun(
        room_id=request.room_id,
        code=request.code,
        language=request.language,
        output=output if not error else error
    )
    db.add(code_run)
    db.commit()
    db.close()
    
    return CodeRunResponse(
        output=output,
        error=error,
        execution_time=exec_time
    )

# WebSocket для реалтайм редактора
@app.websocket("/ws/{room_id}")
async def websocket_endpoint(websocket: WebSocket, room_id: str):
    # Получаем username из query параметров
    username = websocket.query_params.get("username", "Аноним")
    
    await websocket.accept()
    
    # Добавляем соединение в активные
    if room_id not in active_connections:
        active_connections[room_id] = {}
    active_connections[room_id][websocket] = username
    
    # Уведомляем всех о новом пользователе
    await broadcast_to_room(
        room_id, 
        {
            "type": "user_joined",
            "username": username,
            "users": list(active_connections[room_id].values())
        },
        websocket
    )
    
    # Отправляем текущий код новому пользователю
    if room_id in room_code:
        await websocket.send_json({
            "type": "init_code",
            "code": room_code[room_id]
        })
    
    try:
        while True:
            # Получаем сообщение от клиента
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message["type"] == "code_change":
                # Обновляем код в хранилище
                room_code[room_id] = message["code"]
                
                # Рассылаем изменение всем КРОМЕ отправителя
                await broadcast_to_room(
                    room_id,
                    {
                        "type": "code_change",
                        "code": message["code"],
                        "username": username
                    },
                    websocket
                )
            
            elif message["type"] == "cursor_move":
                # Рассылаем позицию курсора всем кроме отправителя
                await broadcast_to_room(
                    room_id,
                    {
                        "type": "cursor_move",
                        "username": username,
                        "cursor": message["cursor"]
                    },
                    websocket
                )
            
    except WebSocketDisconnect:
        # Удаляем соединение при отключении
        if room_id in active_connections and websocket in active_connections[room_id]:
            del active_connections[room_id][websocket]
            
            # Уведомляем всех о выходе пользователя
            if room_id in active_connections:
                await broadcast_to_room(
                    room_id,
                    {
                        "type": "user_left",
                        "username": username,
                        "users": list(active_connections[room_id].values())
                    }
                )

async def broadcast_to_room(room_id: str, message: dict, exclude: WebSocket = None):
    """Отправка сообщения всем в комнате"""
    if room_id in active_connections:
        for connection in active_connections[room_id]:
            if exclude and connection == exclude:
                continue
            try:
                await connection.send_json(message)
            except:
                pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)