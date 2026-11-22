@echo off
rem Copy this file to kiosk.env.bat and edit it for the store PC. kiosk.env.bat is not committed.

rem Speech model folder (without it, only touch ordering works)
rem set KIOSK_STT_MODEL=C:\cafe-voice-kiosk\models\small
rem Speech runs on CPU int8 by default (store PC has no GPU). Only for comparison:
rem set KIOSK_STT_DEVICE=cuda
rem set KIOSK_STT_COMPUTE=float16

rem Only if Chrome/Edge is not found automatically
rem set KIOSK_BROWSER=C:\Program Files\Google\Chrome\Application\chrome.exe

rem Launcher options:
rem   --customer-position x,y   customer window (touch screen)
rem   --staff-position x,y      staff window (second monitor)
rem   --no-staff                only one monitor
rem   --windowed                normal windows instead of full screen
rem Store setup: portrait 1080 touch monitor on the left, staff monitor on the right
set KIOSK_LAUNCH_ARGS=--customer-position 0,0 --staff-position 1080,0
rem Demo setup: laptop screen (1920 wide) = staff, tablet via spacedesk on the right = customer
rem set KIOSK_LAUNCH_ARGS=--customer-position 1920,0 --staff-position 0,0
