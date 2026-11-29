@echo off
echo ========================================================
echo   Neema Shop Mobile - Android Build Script
echo ========================================================
echo.
set "JAVA_HOME=C:\Program Files\Android\Android Studio\jbr"
set "ANDROID_HOME=%LOCALAPPDATA%\Android\Sdk"
set "PATH=%JAVA_HOME%\bin;%PATH%"

echo 1. Syncing Web Assets to Android project...
cd /d "%~dp0"
call npx cap sync

echo.
echo 2. Building Android APK via Gradle...
cd android
call gradlew.bat assembleDebug

if exist "app\build\outputs\apk\debug\app-debug.apk" (
    echo.
    echo ========================================================
    echo   BUILD SUCCESSFUL!
    echo ========================================================
    copy /y "app\build\outputs\apk\debug\app-debug.apk" "..\..\NeemaShop-Mobile-v1.1.apk"
    copy /y "app\build\outputs\apk\debug\app-debug.apk" "..\NeemaShop-Mobile-v1.1.apk"
    echo.
    echo APK successfully copied to:
    echo   - NeemaShop-Mobile-v1.1.apk [in project root]
    echo   - mobile\NeemaShop-Mobile-v1.1.apk
) else (
    echo.
    echo [ERROR] Build failed. Please inspect the log above.
)

pause

