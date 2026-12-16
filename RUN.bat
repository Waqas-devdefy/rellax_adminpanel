@echo off
REM Rellax admin panel automation - double-click this file.
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe

:menu
cls
echo ============================================
echo    Rellax Admin Panel - Automation
echo ============================================
echo   1  Login (type the 6-digit code from your phone)
echo   2  Quick tests      - read-only, changes nothing
echo   3  All flows        - also creates QA-AUTO test data
echo   4  Watch quick tests in a browser window (one test at a time)
echo   5  Watch all flows in a browser window (one test at a time)
echo   6  Open last report
echo   7  Re-check known bugs (FAILED = bug still there, PASSED = fixed)
echo   8  Login other roles (Partner, Provider Manager, Provider User, Break Glass)
echo   9  Test ONE role (Admin, Partner, Provider Manager, Provider User, Break Glass)
echo   0  Exit
echo.
choice /c 1234567890 /n /m "Choose 1-9 or 0: "
set PICK=%errorlevel%
if %PICK%==1 goto login
if %PICK%==2 goto quick
if %PICK%==3 goto all
if %PICK%==4 goto watchquick
if %PICK%==5 goto watchall
if %PICK%==6 goto report
if %PICK%==7 goto bugs
if %PICK%==8 goto roles
if %PICK%==9 goto onerole
goto :eof

:login
%PY% tools\login_once.py
pause
goto menu

:quick
%PY% tools\login_once.py --if-needed || goto loginfailed
%PY% -m pytest
goto done

:all
%PY% tools\login_once.py --if-needed || goto loginfailed
%PY% -m pytest -m "not risky and not logout and not known_bug"
goto done

:watchquick
%PY% tools\login_once.py --if-needed || goto loginfailed
%PY% -m pytest --headed --slowmo 400 -n 0
goto done

:watchall
%PY% tools\login_once.py --if-needed || goto loginfailed
%PY% -m pytest -m "not risky and not logout and not known_bug" --headed --slowmo 400 -n 0
goto done

:roles
echo Checking the 4 logins. A code is asked only for an account that is not logged in.
echo.
%PY% tools\login_once.py --role partner --if-needed
%PY% tools\login_once.py --role manager --if-needed
%PY% tools\login_once.py --role provider --if-needed
%PY% tools\login_once.py --role breakglass --if-needed
echo.
echo Login check finished. This step only logs in, it does not run tests.
echo Next: go back to the menu and choose 9 to test one role, or 2 to test all roles.
pause
goto menu

:onerole
echo.
echo   1 Admin    2 Partner    3 Provider Manager    4 Provider User    5 Break Glass
choice /c 12345 /n /m "Which role? "
set R=%errorlevel%
if %R%==1 set ROLE=admin
if %R%==2 set ROLE=partner
if %R%==3 set ROLE=manager
if %R%==4 set ROLE=provider
if %R%==5 set ROLE=breakglass
%PY% tools\login_once.py --role %ROLE% --if-needed || goto loginfailed
%PY% -m pytest --only-role %ROLE%
goto done

:bugs
%PY% tools\login_once.py --if-needed || goto loginfailed
%PY% -m pytest -m known_bug -n 0 --html=reports/known_bugs.html
start "" "reports\known_bugs.html"
pause
goto menu

:report
start "" "reports\report.html"
goto menu

:loginfailed
echo.
echo Login did not work - see the message above. Tests were not started.
pause
goto menu

:done
start "" "reports\report.html"
echo.
echo Finished. The report opened in your browser. Failed tests have a screenshot, video and trace in reports\failures\
pause
goto menu
