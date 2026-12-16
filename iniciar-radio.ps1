Write-Host "Iniciando Rádio Líder Búzios (Backend + Frontend)..." -ForegroundColor Cyan

foreach ($porta in @(8080, 5173)) {
    Get-NetTCPConnection -LocalPort $porta -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique |
        ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
}

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\backend'; uvicorn app.main:app --reload --port 8080"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\frontend'; npm run dev"

Start-Sleep -Seconds 2
Start-Process "http://localhost:5173"
