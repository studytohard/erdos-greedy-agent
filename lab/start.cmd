@echo off
cd /d "%~dp0.."
if exist "D:\anaconda\python.exe" (
  "D:\anaconda\python.exe" -m streamlit run lab/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
) else (
  python -m streamlit run lab/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
)
pause
