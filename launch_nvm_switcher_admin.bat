@echo off
setlocal
set "SCRIPT=%~dp0nvm_switcher.pyw"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "if (Get-Command pythonw -ErrorAction SilentlyContinue) { Start-Process pythonw -ArgumentList '""%SCRIPT%""' -Verb RunAs } else { Start-Process python -ArgumentList '""%SCRIPT%""' -Verb RunAs }"
