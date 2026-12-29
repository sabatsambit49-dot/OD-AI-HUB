@echo off
setlocal enabledelayedexpansion
title ODAIHUB - Safe Push to Branch and Raise PR
echo ====================================================================
echo   ODAIHUB Educational Portal - Safe Branch Push ^& PR Generator
echo ====================================================================
echo.

where git >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Git is not installed or not in your PATH.
    echo Please install Git from https://git-scm.com/
    pause
    exit /b 1
)

cd /d "%~dp0"

echo [*] Checking repository status...
git rev-parse --is-inside-work-tree >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Current directory is not a git repository.
    pause
    exit /b 1
)

REM Get current remote URL
for /f "tokens=*" %%a in ('git config --get remote.origin.url') do set REPO_URL=%%a
if "!REPO_URL!"=="" (
    echo [ERROR] Remote 'origin' is not set.
    pause
    exit /b 1
)
echo [*] Remote origin: !REPO_URL!

REM Convert git@github.com:owner/repo.git or https://... to clean web URL
set CLEAN_URL=!REPO_URL!
set CLEAN_URL=!CLEAN_URL:git@github.com:=https://github.com/!
set CLEAN_URL=!CLEAN_URL:https://odaihub@github.com/=https://github.com/!
set CLEAN_URL=!CLEAN_URL:https://sambitsabat515-ui@github.com/=https://github.com/!
if "!CLEAN_URL:~-4!"==".git" set CLEAN_URL=!CLEAN_URL:~0,-4!

echo [*] Target GitHub repository: !CLEAN_URL!
echo.

REM Prompt for branch name
set DEFAULT_BRANCH=fix/server-and-upload-enhancements
echo Enter the branch name you want to create/push:
set /p BRANCH_NAME="[Press Enter for: !DEFAULT_BRANCH!]: "
if "!BRANCH_NAME!"=="" set BRANCH_NAME=!DEFAULT_BRANCH!

echo.
echo [*] Switching to branch '!BRANCH_NAME!'...
git checkout -B !BRANCH_NAME!
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to switch to branch '!BRANCH_NAME!'.
    pause
    exit /b 1
)

echo.
echo [*] Safe staging: Only staging modified and new project files.
echo [*] Existing repository files are preserved (no files deleted).

REM Stage project directories safely
if exist "backend" git add backend
if exist "frontend" git add frontend
if exist "deploy" git add deploy
if exist "database\edutrack.db" git add database\edutrack.db
if exist "README.md" git add README.md
if exist "push_branch_pr.bat" git add push_branch_pr.bat

echo.
git status --short
echo.

set DEFAULT_MSG=feat: add one-click delete, deduplicate and server deployment fixes
echo Enter commit message:
set /p COMMIT_MSG="[Press Enter for: '!DEFAULT_MSG!']: "
if "!COMMIT_MSG!"=="" set COMMIT_MSG=!DEFAULT_MSG!

echo.
echo [*] Committing changes...
git commit -m "!COMMIT_MSG!"
if %ERRORLEVEL% neq 0 (
    echo [!] No new changes to commit, or commit already exists.
)

echo.
echo [*] Pushing branch '!BRANCH_NAME!' to origin...
git push -u origin !BRANCH_NAME!

if %ERRORLEVEL% equ 0 (
    echo.
    echo ====================================================================
    echo   [SUCCESS] Branch '!BRANCH_NAME!' pushed successfully!
    echo ====================================================================
    echo.
    echo When you merge this Pull Request on GitHub:
    echo   - Only your changed files will be overwritten.
    echo   - All other existing files in the main branch remain intact.
    echo.
    set PR_URL=!CLEAN_URL!/compare/main...!BRANCH_NAME!?expand=1
    echo --------------------------------------------------------------------
    echo Direct Pull Request Link:
    echo !PR_URL!
    echo --------------------------------------------------------------------
    echo.
    echo Opening Pull Request page in your default browser...
    start "" "!PR_URL!" 2>nul
) else (
    echo.
    echo [!] Push failed. You may need to authenticate or check network.
)

echo.
pause
