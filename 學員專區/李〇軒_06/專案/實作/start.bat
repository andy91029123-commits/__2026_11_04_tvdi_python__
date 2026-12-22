@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import streamlit, pandas, numpy, sklearn" >nul 2>&1
    if not errorlevel 1 goto run_venv
)

where py >nul 2>&1
if errorlevel 1 goto missing_python
py -3 -c "import streamlit, pandas, numpy, sklearn" >nul 2>&1
if errorlevel 1 goto missing_packages
goto run_python

:run_venv
".venv\Scripts\python.exe" -m streamlit run app.py
goto finish

:run_python
py -3 -m streamlit run app.py
goto finish

:missing_python
echo.
echo 找不到 Python 啟動器 py，請先安裝 Python 3。
goto setup

:missing_packages
echo.
echo 找到 Python，但儀表板依賴尚未安裝。

:setup
echo 請在此資料夾執行以下命令後，再重新點選 start.bat：
echo   py -3 -m venv .venv
echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
pause
exit /b 1

:finish
if errorlevel 1 (
    echo.
    echo 儀表板啟動失敗，請檢查上方錯誤訊息。
    pause
)
