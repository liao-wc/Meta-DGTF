<#
构建 llama-wackMall-hybrid（或任意 llama.cpp 源码树）的 CUDA 版本。

为什么用 PowerShell：Git Bash 里 MSVC 环境变量（vcvars64.bat）无法持久化，
必须在同一个 cmd/PowerShell 会话里 call 完再 cmake。

用法：
  powershell -ExecutionPolicy Bypass -File scripts/local_model/build_llama_cuda.ps1 `
      -SourceDir "D:\...\tools\llama-wackMall-hybrid" -Arch 75

参数：
  -SourceDir  llama.cpp 源码根（含 CMakeLists.txt）
  -Arch       CUDA 架构，1660 Ti = 75
  -Target     默认 llama-server
#>
param(
    [Parameter(Mandatory = $true)][string]$SourceDir,
    [int]$Arch = 75,
    [string]$Target = "llama-server"
)

$ErrorActionPreference = "Stop"

$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) { throw "vswhere 不存在，VS Build Tools 未安装" }
$vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) { throw "找不到带 C++ 工具链的 VS 安装" }
Write-Host "[1/4] VS: $vsPath"

$vcvars = Join-Path $vsPath "VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) { throw "vcvars64.bat 不存在: $vcvars" }

$cmake = Join-Path $vsPath "Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
if (-not (Test-Path $cmake)) {
    $cmake = (Get-Command cmake.exe -ErrorAction SilentlyContinue).Source
}
if (-not $cmake) { throw "找不到 cmake.exe" }
Write-Host "[2/4] CMake: $cmake"

$cuda = "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.6"
if (-not (Test-Path "$cuda\bin\nvcc.exe")) { throw "找不到 nvcc: $cuda" }
Write-Host "[3/4] CUDA: $cuda"

$build = Join-Path $SourceDir "build-win"
if (Test-Path $build) { Remove-Item -Recurse -Force $build }
New-Item -ItemType Directory -Path $build | Out-Null

$bat = @"
@echo off
call "$vcvars"
set "PATH=$cuda\bin;%PATH%"
cd /d "$SourceDir"
"$cmake" -B "$build" -G "Visual Studio 17 2022" -A x64 ^
  -DGGML_CUDA=ON ^
  -DCMAKE_CUDA_ARCHITECTURES=$Arch ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DLLAMA_CURL=OFF
if errorlevel 1 exit /b 1
"$cmake" --build "$build" --config Release --target $Target -j
if errorlevel 1 exit /b 1
echo BUILD_OK
"@

$batPath = Join-Path $env:TEMP "dgtf_build_llama.bat"
Set-Content -Path $batPath -Value $bat -Encoding ASCII
Write-Host "[4/4] 开始构建（约 10-30 分钟）..."
& cmd.exe /c $batPath
if ($LASTEXITCODE -ne 0) { throw "构建失败，退出码 $LASTEXITCODE" }

$exe = Get-ChildItem -Path $build -Recurse -Filter "$Target.exe" |
    Select-Object -First 1
if (-not $exe) { throw "构建报成功但找不到 $Target.exe" }
Write-Host "OK: $($exe.FullName)"
$exe.FullName
