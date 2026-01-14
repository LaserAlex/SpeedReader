@echo off
REM Build SpeedReader executable using PyInstaller

echo ========================================
echo Building SpeedReader.exe
echo ========================================

REM Check if PyInstaller is installed
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo PyInstaller not found. Installing...
    pip install pyinstaller
)

REM Clean previous builds
if exist "dist" rmdir /s /q dist
if exist "build" rmdir /s /q build

REM Build the executable
python -m PyInstaller --onefile --noconsole --name SpeedReader ^
    --icon=assets\icon.ico ^
    --add-data "assets\icon.ico;assets" ^
    --hidden-import=pynput.keyboard._win32 ^
    --hidden-import=pynput.mouse._win32 ^
    speed_reader.py

if errorlevel 1 (
    echo.
    echo Build FAILED!
    pause
    exit /b 1
)

echo.
echo ========================================
echo Build complete: dist\SpeedReader.exe
echo ========================================
echo.

REM Check if Inno Setup is available
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
    echo Building installer...
    "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" installer.iss
    if errorlevel 1 (
        echo Installer build failed!
    ) else (
        echo Installer created: dist\SpeedReader_Setup_1.0.0.exe
    )
) else (
    echo.
    echo Inno Setup not found. Skipping installer creation.
    echo Install Inno Setup 6 to build the installer.
)

echo.
pause
