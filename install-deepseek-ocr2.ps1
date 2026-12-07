<#
.SYNOPSIS
    Install DeepSeek-OCR-2 (transformers inference path) on Windows.
.DESCRIPTION
    Creates an isolated Python environment (conda if available, otherwise a local
    venv), installs PyTorch 2.6.0 (CUDA 11.8) and this app's requirements, and can
    download the model weights.

    Uses the Transformers inference path. vLLM is Linux-only and is NOT installed.

    Model download is RESUME-SAFE: partial chunks are kept under
    <local_dir>\.cache\huggingface\download and a re-run (or -ResumeModel) picks up
    exactly where it stopped using HTTP range requests.
.PARAMETER EnvName
    Name of the conda environment to create when conda is used. Default: deepseek-ocr2
.PARAMETER PythonVersion
    Python version used for the conda environment. Default: 3.12.9
.PARAMETER UseVenv
    Force a local venv (folder .venv) instead of conda.
.PARAMETER TryFlashAttn
    Attempt to build/install flash-attn==2.7.3. Building on Windows usually fails;
    if it does, use _attn_implementation='sdpa' in the model loading code instead.
.PARAMETER DownloadModel
    Also download the model weights (deepseek-ai/DeepSeek-OCR-2) to ./models/DeepSeek-OCR-2.
.PARAMETER ResumeModel
    Skip everything except resuming the model download. Requires an environment from a
    previous install. Re-running the full script with -DownloadModel also resumes.
.EXAMPLE
    .\install-deepseek-ocr2.ps1 -DownloadModel
.EXAMPLE
    .\install-deepseek-ocr2.ps1 -ResumeModel
#>
[CmdletBinding()]
param(
    [string]$EnvName = "deepseek-ocr2",
    [string]$PythonVersion = "3.12.9",
    [switch]$UseVenv,
    [switch]$TryFlashAttn,
    [switch]$DownloadModel,
    [switch]$ResumeModel
)

$ErrorActionPreference = 'Stop'
$Root = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$RequirementsFile = Join-Path $Root 'requirements.txt'
$VenvDir = Join-Path $Root '.venv'
$ModelsDir = Join-Path $Root 'models'
$ModelLocalDir = Join-Path $ModelsDir 'DeepSeek-OCR-2'

function Write-Step { param([string]$Msg) Write-Host "`n==> $Msg" -ForegroundColor Cyan }

function Test-Cmd {
    param([string]$Name)
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    return ($null -ne $cmd)
}

# Invoke the environment's python with an array of arguments (each becomes a
# separate argv entry, so quoting/paths with spaces are handled correctly).
function Invoke-EnvPython {
    param([string[]]$PyArgs)
    if ($UseConda) {
        & conda run -n $EnvName python @PyArgs
    } else {
        & $EnvPython @PyArgs
    }
}

# Snapshot-download the model. huggingface_hub keeps partially downloaded chunks
# under $ModelLocalDir\.cache\huggingface\download and resumes them on re-run.
function Invoke-ModelDownload {
    Write-Step "Downloading model deepseek-ai/DeepSeek-OCR-2 (~12GB, resumable)"
    Write-Host "Partial chunks live in '$ModelLocalDir\.cache\huggingface\download'."
    Write-Host "Interrupted? Re-run this script (or use -ResumeModel) to continue from where it stopped."
    $free = (Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Root -eq [System.IO.Path]::GetPathRoot($ModelLocalDir) }).Free
    if ($free -and $free -lt 15GB) {
        Write-Host "WARNING: less than ~15GB free on that drive; the model may need more space." -ForegroundColor Yellow
    }
    $code = "from huggingface_hub import snapshot_download; snapshot_download('deepseek-ai/DeepSeek-OCR-2', local_dir=r'$ModelLocalDir')"
    Invoke-EnvPython @('-c', $code)
    if (-not $?) { throw "Model download failed. Re-run with -ResumeModel to continue from where it stopped." }
}
$UseConda = (-not $UseVenv) -and (Test-Cmd conda)
if (-not $UseConda) {
    $EnvPython = Join-Path $VenvDir 'Scripts\python.exe'
}
if ($ResumeModel) {
    if (-not $UseConda) {
        if (-not (Test-Path -LiteralPath $EnvPython)) {
            throw "venv python not found at '$EnvPython'. Run the full install first: .\install-deepseek-ocr2.ps1 -DownloadModel"
        }
    }
    New-Item -ItemType Directory -Force -Path $ModelsDir | Out-Null
    Invoke-ModelDownload
    Write-Host "`nModel resume finished. Weights are in '$ModelLocalDir'." -ForegroundColor Green
    exit 0
}
Write-Step "Checking prerequisites (python)"
if ($UseConda) {
    Write-Host "conda detected; using environment '$EnvName' (python $PythonVersion)."
} else {
    if (-not (Test-Cmd python)) {
        throw "python was not found and conda is not installed. Install Python 3.10+ or Miniconda: https://docs.conda.io/en/latest/miniconda.html"
    }
    Write-Host "Using local venv at '$VenvDir'."
}
if ($UseConda) {
    Write-Step "Creating conda environment '$EnvName'"
    conda create -n $EnvName python=$PythonVersion -y
    if (-not $?) { throw "conda create failed." }
} else {
    Write-Step "Creating venv at '$VenvDir'"
    if (-not (Test-Path -LiteralPath $VenvDir)) {
        python -m venv $VenvDir
        if (-not $?) { throw "venv creation failed." }
    }
}
Write-Step "Upgrading pip"
Invoke-EnvPython @('-m', 'pip', 'install', '--upgrade', 'pip')
if (-not $?) { throw "pip upgrade failed." }

Write-Step "Installing PyTorch 2.6.0 (CUDA 11.8)"
Invoke-EnvPython @('-m', 'pip', 'install', 'torch==2.6.0', 'torchvision==0.21.0', 'torchaudio==2.6.0', '--index-url', 'https://download.pytorch.org/whl/cu118')
if (-not $?) { throw "PyTorch install failed." }

Write-Step "Installing app requirements"
Invoke-EnvPython @('-m', 'pip', 'install', '-r', $RequirementsFile)
if (-not $?) { throw "requirements install failed." }

if ($TryFlashAttn) {
    Write-Step "Attempting to install flash-attn==2.7.3 (experimental on Windows)"
    Invoke-EnvPython @('-m', 'pip', 'install', 'flash-attn==2.7.3', '--no-build-isolation')
    if (-not $?) {
        Write-Host "`nWARNING: flash-attn could not be built on Windows." -ForegroundColor Yellow
        Write-Host "This is expected. Use _attn_implementation='sdpa' when loading the model instead." -ForegroundColor Yellow
    }
}
if ($DownloadModel) {
    Write-Step "Installing huggingface_hub for model download"
    Invoke-EnvPython @('-m', 'pip', 'install', '-U', 'huggingface_hub')
    if (-not $?) { throw "huggingface_hub install failed." }
    New-Item -ItemType Directory -Force -Path $ModelsDir | Out-Null
    Invoke-ModelDownload
}
Write-Step "Verifying installation"
Invoke-EnvPython @('-c', 'import torch, transformers; print(''torch'', torch.__version__, ''| cuda available:'', torch.cuda.is_available()); print(''transformers'', transformers.__version__)')
if (-not $?) { throw "Verification failed." }

Write-Host "`n==============================================================" -ForegroundColor Green
Write-Host "DeepSeek-OCR-2 installation complete." -ForegroundColor Green
Write-Host "==============================================================" -ForegroundColor Green
if ($UseConda) {
    Write-Host "Activate with:  conda activate $EnvName"
} else {
    Write-Host "Activate with:  & '$VenvDir\Scripts\Activate.ps1'"
}
Write-Host "Start the web app from '$Root' with: python server.py"
if ($DownloadModel) {
    Write-Host "Model weights:   '$ModelLocalDir'"
    Write-Host "Resume a partial download anytime with:  .\install-deepseek-ocr2.ps1 -ResumeModel"
}
Write-Host ""
Write-Host "The app already uses SDPA attention; flash-attn is optional." -ForegroundColor Yellow
