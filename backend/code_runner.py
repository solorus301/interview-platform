import docker
import time
import tempfile
import os
from typing import Tuple

class CodeRunner:
    def __init__(self):
        try:
            self.client = docker.from_env()
        except Exception as e:
            print(f"Ошибка подключения к Docker: {e}")
            print("Убедитесь, что Docker Desktop запущен!")
            self.client = None
        
    def run_python(self, code: str) -> Tuple[str, float, str]:
        """Запускает Python код в Docker контейнере"""
        if not self.client:
            return "", 0, "Docker не доступен. Убедитесь, что Docker Desktop запущен."
            
        start_time = time.time()
        
        # Создаем временный файл с кодом
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
            f.write(code)
            temp_file = f.name
        
        try:
            # Для Windows нужно использовать абсолютные пути
            abs_temp_dir = os.path.dirname(os.path.abspath(temp_file))
            file_name = os.path.basename(temp_file)
            
            # Запускаем контейнер с ограниченными ресурсами
            container = self.client.containers.run(
                'python:3.9-slim',
                f'python {file_name}',
                volumes={abs_temp_dir: {'bind': '/code', 'mode': 'ro'}},
                working_dir='/code',
                mem_limit='128m',
                cpu_period=100000,
                cpu_quota=50000,
                network_disabled=True,
                remove=True,
                detach=True
            )
            
            # Ждем результат максимум 5 секунд
            result = container.wait(timeout=5)
            logs = container.logs(stdout=True, stderr=True).decode('utf-8')
            
            execution_time = time.time() - start_time
            return logs, execution_time, ""
            
        except docker.errors.ContainerError as e:
            return "", time.time() - start_time, f"Ошибка выполнения: {str(e)}"
        except docker.errors.APIError as e:
            return "", time.time() - start_time, f"Ошибка Docker API: {str(e)}"
        except Exception as e:
            return "", time.time() - start_time, f"Ошибка: {str(e)}"
        finally:
            # Удаляем временный файл
            try:
                os.unlink(temp_file)
            except:
                pass
    
    def run_code(self, code: str, language: str) -> Tuple[str, float, str]:
        """Универсальный метод запуска кода"""
        language = language.lower()
        
        if language == 'python':
            return self.run_python(code)
        elif language == 'javascript':
            return "", 0, "JavaScript пока не поддерживается на Windows"
        else:
            return "", 0, f"Язык {language} пока не поддерживается"