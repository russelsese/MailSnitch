@echo off
setlocal

set SMTP=smtp://localhost:1025
set HTTP=http://localhost:8025
set TMPFILE=%TEMP%\snitchmail_test.eml

:: Write the test email to a temp file
(
  echo From: sender@example.com
  echo To: recipient@example.com
  echo Subject: Hello from SnitchMail
  echo.
  echo This is a test email sent from test_email.bat.
) > "%TMPFILE%"

echo Sending test email via SMTP...
curl --silent --show-error ^
  --mail-from sender@example.com ^
  --mail-rcpt recipient@example.com ^
  --upload-file "%TMPFILE%" ^
  %SMTP%

if %ERRORLEVEL% neq 0 (
  echo [FAIL] curl returned error %ERRORLEVEL%. Is SnitchMail running?
  del "%TMPFILE%"
  exit /b %ERRORLEVEL%
)

echo [OK] Email sent.
echo.
echo Fetching captured messages...
curl --silent %HTTP%/api/v2/messages | python -m json.tool

del "%TMPFILE%"
endlocal
