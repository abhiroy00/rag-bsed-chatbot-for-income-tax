# Starts API (http://localhost:8000, docs at /docs) and UI (http://localhost:5173) without Docker.
# First run:  cd backend; uv venv --python 3.12 .venv; uv pip install --python .venv\Scripts\python.exe -r requirements.txt
#             cd ..\frontend; npm install
$root = $PSScriptRoot
if (-not (Test-Path "$root\backend\.env")) { Copy-Item "$root\backend\.env.local.example" "$root\backend\.env" }
Start-Process powershell -WorkingDirectory "$root\backend" -ArgumentList "-NoExit","-Command",".\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --reload"
Start-Process powershell -WorkingDirectory "$root\frontend" -ArgumentList "-NoExit","-Command","npm run dev"
Write-Host "Open http://localhost:5173 - the FIRST account you register becomes super admin."
