@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 妆研 Face Studio

echo ============================================
echo   妆研 Face Studio - 素颜面部分析与妆容推荐
echo ============================================
echo.

python -c "import flask, cv2, numpy, PIL, mediapipe" 2>nul
if errorlevel 1 (
  echo [1/2] 首次运行，正在安装依赖，请保持网络畅通...
  python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo 依赖安装失败，请手动执行: python -m pip install -r requirements.txt
    pause
    exit /b 1
  )
) else (
  echo [1/2] 依赖已就绪
)

echo [2/2] 正在启动服务...
echo 启动后请在浏览器打开: http://127.0.0.1:5000
echo 关闭本窗口或按 Ctrl+C 即可停止服务
echo.
python app.py
pause
