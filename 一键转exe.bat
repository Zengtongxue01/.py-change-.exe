@echo off
chcp 65001 >nul
setlocal
title py → exe 转换器

cd /d "%~dp0"

if "%~1"=="" (
    echo 请把要转换的 .py 文件拖到本文件上，松手即可。
    echo.
    pause
    exit /b 1
)

where py >nul 2>nul
if %errorlevel%==0 (
    set "PYRUN=py -3"
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set "PYRUN=python"
    ) else (
        echo [x] 没有检测到 Python，请先安装 Python 3 并勾选 Add to PATH。
        echo     下载： https://www.python.org/downloads/windows/
        pause
        exit /b 1
    )
)

%PYRUN% "%~dp0make_exe.py" %*
if %errorlevel% neq 0 (
    echo.
    echo [x] 转换失败，请看上面的报错信息。
)
pause
