@echo off
rem Builds native\opseccam.dll (needs Visual Studio 2022 Build Tools + Windows 11 SDK)
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d "%~dp0"
cl /nologo /LD /EHsc /O2 /MT /W3 /DUNICODE /D_UNICODE opseccam.cpp /link /DEF:opseccam.def /OUT:opseccam.dll >build.log 2>&1 && echo BUILD_OK || type build.log
del /q opseccam.obj opseccam.exp 2>nul
