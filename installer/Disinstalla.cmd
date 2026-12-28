@echo off
setlocal
rem Runs Install.ps1 with the 64-bit PowerShell. The execution policy is bypassed for this process only.
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if exist "%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe" set "PS=%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe"
if exist "%~dp0Install.ps1" goto run
rem Opened from inside the ZIP file: Windows extracted only this file.
"%PS%" -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; $t = if ((Get-UICulture).TwoLetterISOLanguageName -eq 'it') { 'Prima estrai tutto il contenuto del file ZIP in una cartella, poi avvia ' + '%~nx0' + ' da quella cartella.' } else { 'First extract the whole ZIP file to a folder, then run ' + '%~nx0' + ' from that folder.' }; [void][Windows.Forms.MessageBox]::Show($t, 'NVDA - Kodi')"
exit /b 1
:run
"%PS%" -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0Install.ps1" -Uninstall %*
exit /b %ERRORLEVEL%
