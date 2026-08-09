@echo off
setlocal

set DIRNAME=%~dp0
set APP_BASE_NAME=%~n0
set GRADLE_VERSION=8.13
if "%GRADLE_USER_HOME%"=="" set "GRADLE_USER_HOME=%USERPROFILE%\.gradle"
set GRADLE_DIST_DIR=%GRADLE_USER_HOME%\wrapper\dists\gradle-%GRADLE_VERSION%-bin
set GRADLE_HOME=%GRADLE_DIST_DIR%\gradle-%GRADLE_VERSION%
set GRADLE_BIN=%GRADLE_HOME%\bin\gradle.bat

if not exist "%GRADLE_BIN%" (
  for /d %%D in ("%GRADLE_DIST_DIR%\*") do (
    if exist "%%D\gradle-%GRADLE_VERSION%\bin\gradle.bat" (
      set "GRADLE_HOME=%%D\gradle-%GRADLE_VERSION%"
      set "GRADLE_BIN=%%D\gradle-%GRADLE_VERSION%\bin\gradle.bat"
    )
  )
)

if not exist "%GRADLE_BIN%" (
  echo Gradle %GRADLE_VERSION% was not found locally. Downloading from services.gradle.org...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $dist='%GRADLE_DIST_DIR%'; $zip=Join-Path $dist 'gradle-%GRADLE_VERSION%-bin.zip'; New-Item -ItemType Directory -Force -Path $dist | Out-Null; Invoke-WebRequest -Uri 'https://services.gradle.org/distributions/gradle-%GRADLE_VERSION%-bin.zip' -OutFile $zip; Expand-Archive -Force -Path $zip -DestinationPath $dist"
)

if not exist "%GRADLE_BIN%" (
  echo Unable to locate Gradle executable at %GRADLE_BIN%
  exit /b 1
)

"%GRADLE_BIN%" %*
endlocal
