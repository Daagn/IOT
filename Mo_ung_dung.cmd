@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
pushd "%~dp0"
if errorlevel 1 (
    echo Không mở được thư mục ứng dụng. Hãy giải nén toàn bộ gói vào một thư mục trên máy.
    pause
    exit /b 1
)
if not exist "encoder.onnx" goto missing_files
if not exist "classifier.npz" goto missing_files
if not exist "requirements.txt" goto missing_files
if not exist "xem_anh.py" goto missing_files

set "venv_python=.venv\Scripts\python.exe"
if exist "%venv_python%" goto check_packages
set "check_python=import struct,sys,tkinter,venv; sys.exit(not (sys.version_info[:2] in [(3,11),(3,12),(3,13),(3,14)] and struct.calcsize('P') == 8))"
set "bootstrap=py -3.11"
%bootstrap% -c "%check_python%" >nul 2>nul
if not errorlevel 1 goto make_env
set "bootstrap=python"
%bootstrap% -c "%check_python%" >nul 2>nul
if not errorlevel 1 goto make_env
set "bootstrap=py -3"
%bootstrap% -c "%check_python%" >nul 2>nul
if not errorlevel 1 goto make_env
echo Cần Python 64-bit có Tkinter. Hãy cài Python 3.11 từ python.org rồi mở lại tệp này.
goto failed

:make_env
echo Đang tạo môi trường Python trong thư mục ứng dụng...
%bootstrap% -m venv ".venv"
if errorlevel 1 (
    echo Hãy kiểm tra quyền ghi vào thư mục ứng dụng và dung lượng đĩa.
    goto failed
)

:check_packages
"%venv_python%" -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    echo Môi trường Python hiện tại thiếu Tkinter hoặc đã bị di chuyển.
    echo Hãy cài Python 3.11 với Tcl/Tk và giải nén gói ứng dụng vào một thư mục mới.
    goto failed
)
rem Compare installed versions with the pinned inference dependencies before running pip.
"%venv_python%" -c "from importlib.metadata import version; from pathlib import Path; import sys; pins=[s.split('==') for s in Path('requirements.txt').read_text().splitlines() if s.strip()]; sys.exit(not all(version(name) == wanted for name,wanted in pins))" >nul 2>nul
if not errorlevel 1 goto run_app
echo Đang cài thư viện cho ứng dụng. Máy cần kết nối Internet trong bước này.
"%venv_python%" -m pip install --disable-pip-version-check -r "requirements.txt"
if errorlevel 1 (
    echo Cài thư viện chưa thành công. Hãy kiểm tra kết nối mạng và thông báo ở trên rồi thử lại.
    goto failed
)

:run_app
"%venv_python%" "xem_anh.py"
if errorlevel 1 (
    echo Ứng dụng gặp lỗi. Bạn có thể sao chép thông báo ở trên để kiểm tra.
    goto failed
)
popd
exit /b 0

:missing_files
echo Thiếu tệp mô hình hoặc chương trình. Hãy giải nén toàn bộ gói trước khi chạy.
:failed
pause
popd
exit /b 1
