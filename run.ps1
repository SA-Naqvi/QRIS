# Starts the API (which also serves the built UI) on http://localhost:8000
$env:PYTHONUTF8 = 1
Set-Location "$PSScriptRoot\backend"
& "$PSScriptRoot\.venv\Scripts\python.exe" -W ignore -m uvicorn app:app --port 8000
