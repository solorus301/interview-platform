// Получаем параметры из URL
const urlParams = new URLSearchParams(window.location.search);
const roomId = document.getElementById('roomId').textContent;
const username = urlParams.get('username') || 'Аноним';

let editor = null;
let socket = null;
let remoteCursors = {};

// Инициализация Monaco Editor
require.config({ paths: { vs: 'https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.34.1/min/vs' } });

require(['vs/editor/editor.main'], function () {
    // Создаем редактор
    editor = monaco.editor.create(document.getElementById('editor'), {
        value: '# Загрузка...',
        language: 'python',
        theme: 'vs-dark',
        automaticLayout: true,
        fontSize: 14,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        wordWrap: 'on'
    });

    // Подключаемся к WebSocket
    connectWebSocket();

    // Отслеживаем изменения кода
    editor.onDidChangeModelContent((event) => {
        if (socket && socket.connected) {
            const code = editor.getValue();
            socket.send(JSON.stringify({
                type: 'code_change',
                code: code
            }));
        }
    });

    // Отслеживаем движение курсора
    editor.onDidChangeCursorPosition((event) => {
        if (socket && socket.connected) {
            socket.send(JSON.stringify({
                type: 'cursor_move',
                cursor: {
                    lineNumber: event.position.lineNumber,
                    column: event.position.column
                }
            }));
        }
    });
});

function connectWebSocket() {
    socket = io('ws://localhost:8000/ws/' + roomId, {
        query: { username: username },
        transports: ['websocket']
    });

    socket.on('connect', () => {
        console.log('Connected to room:', roomId);
    });

    socket.on('message', (data) => {
        handleWebSocketMessage(data);
    });

    socket.on('disconnect', () => {
        console.log('Disconnected from room');
    });
}

function handleWebSocketMessage(data) {
    switch (data.type) {
        case 'init_code':
            if (editor && data.code) {
                editor.setValue(data.code);
            }
            break;

        case 'code_change':
            if (editor && data.username !== username) {
                const currentPosition = editor.getPosition();
                editor.setValue(data.code);
                if (currentPosition) {
                    editor.setPosition(currentPosition);
                }
            }
            break;

        case 'cursor_move':
            if (data.username !== username) {
                showRemoteCursor(data.username, data.cursor);
            }
            break;

        case 'user_joined':
            updateUsersList(data.users);
            showNotification(`👤 ${data.username} присоединился`);
            break;

        case 'user_left':
            updateUsersList(data.users);
            showNotification(`👋 ${data.username} покинул комнату`);
            break;
    }
}

function showRemoteCursor(username, cursor) {
    // Удаляем старый курсор этого пользователя
    if (remoteCursors[username]) {
        remoteCursors[username].dispose();
    }

    // Создаем новый курсор
    const decoration = {
        range: new monaco.Range(cursor.lineNumber, cursor.column, cursor.lineNumber, cursor.column + 1),
        options: {
            className: 'remote-cursor',
            hoverMessage: { value: `**${username}**` }
        }
    };

    remoteCursors[username] = editor.createDecorationsCollection([decoration]);
}

function updateUsersList(users) {
    const usersList = document.getElementById('usersList');
    usersList.innerHTML = '';

    users.forEach(user => {
        const li = document.createElement('li');
        li.textContent = user;
        if (user === username) {
            li.style.fontWeight = 'bold';
            li.style.color = '#667eea';
        }
        usersList.appendChild(li);
    });
}

function showNotification(message) {
    // Простое уведомление, можно улучшить
    console.log(message);
}

async function runCode() {
    const code = editor.getValue();
    const language = document.getElementById('roomLanguage').value;
    const outputElement = document.getElementById('output');

    outputElement.textContent = 'Выполнение...';

    try {
        const response = await fetch('/api/run', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                code: code,
                language: language,
                room_id: roomId
            })
        });

        const result = await response.json();

        if (result.error) {
            outputElement.textContent = `Ошибка: ${result.error}`;
        } else {
            outputElement.textContent = result.output || 'Код выполнен успешно (нет вывода)';
        }

        if (result.execution_time) {
            outputElement.textContent += `\n\n⏱ Время выполнения: ${result.execution_time.toFixed(3)}с`;
        }

    } catch (error) {
        outputElement.textContent = `Ошибка при выполнении: ${error.message}`;
    }
}

function changeLanguage() {
    const language = document.getElementById('roomLanguage').value;
    monaco.editor.setModelLanguage(editor.getModel(), language);
}

function copyRoomId() {
    const roomId = document.getElementById('roomId').textContent;
    const url = window.location.href;

    navigator.clipboard.writeText(url).then(() => {
        alert('Ссылка на комнату скопирована!');
    });
}

// Загружаем информацию о комнате
fetch(`/api/rooms/${roomId}`)
    .then(response => response.json())
    .then(room => {
        document.getElementById('roomLanguage').value = room.language;
        if (editor) {
            monaco.editor.setModelLanguage(editor.getModel(), room.language);
        }
    })
    .catch(error => {
        console.error('Error loading room:', error);
    });