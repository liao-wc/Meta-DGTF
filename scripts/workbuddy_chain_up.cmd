@echo off
chcp 65001 >NUL
cd /d "D:\Meta-DGTF-道生三阶模型"
"local_model\envs\dgtf_llm_env\Scripts\pythonw.exe" "scripts\workbuddy_chain_watchdog.py" --interval 20
