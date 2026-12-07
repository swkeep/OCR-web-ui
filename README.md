# DeepSeek OCR 2

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-3-42b883?logo=vuedotjs&logoColor=white)
![Transformers](https://img.shields.io/badge/Hugging_Face-Transformers-FFD21E?logo=huggingface&logoColor=black)
![CUDA](https://img.shields.io/badge/NVIDIA-CUDA-76B900?logo=nvidia&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D4?logo=windows&logoColor=white)

![DeepSeek OCR 2 preview](.github/images/preview.jpg)

A local desktop web app for running **DeepSeek-OCR-2** on images and PDFs. Organize documents into projects, run OCR on an NVIDIA GPU, review the results, and export recognized text as Markdown or Word documents.

## Download for Windows

Visit the [GitHub Releases page](https://github.com/swkeep/OCR-web-ui/releases/latest) to download a published version.

**There is no one-click Windows installer attached yet.** Until one is published, the Releases page only provides the project source code, which requires the setup steps below and a separate model download of about 12 GB.

## Features

- Create projects and upload image or PDF documents.
- Run DeepSeek-OCR-2 locally through the Transformers inference stack.
- Track processing progress and view extracted text and page results.
- Export recognized content to Markdown or DOCX.
- Keep uploaded documents, project data, and model weights on your computer.
- Run OCR in a separate worker process so an inference or CUDA failure does not bring down the web server.

## Requirements

- Windows 10 or 11, 64-bit
- NVIDIA GPU with CUDA support and a current NVIDIA driver
- Python 3.12 and Git
- Node.js 20+ and npm to build the frontend
- About 15 GB of free disk space for the model weights, plus space for your documents

This repository's installer sets up the Windows Transformers configuration.

## Install

Clone the repository, open PowerShell in the project folder, and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\install-deepseek-ocr2.ps1 -DownloadModel
```

The installer creates a Conda environment when Conda is available, or a local `.venv` otherwise. It installs the Python dependencies and downloads `deepseek-ai/DeepSeek-OCR-2` into `models/DeepSeek-OCR-2`. The model download is large and can be resumed after an interruption:

```powershell
.\install-deepseek-ocr2.ps1 -ResumeModel
```

To install the environment first and download the model later, run the installer without `-DownloadModel`, then use `-ResumeModel`.

Build the Vue interface after cloning or changing frontend dependencies:

```powershell
Set-Location .\frontend
npm ci
npm run build
Set-Location ..
```

## Run

Start the app using the local virtual environment:

```powershell
& .\.venv\Scripts\python.exe .\server.py
```

If you installed with Conda, activate the environment created by the installer and run `python .\server.py` instead. Open [http://localhost:8787](http://localhost:8787) in your browser. The model loads when you first run OCR; leave the server terminal open while using the app.

For frontend development, start the Python server in one terminal, then in another terminal run:

```powershell
Set-Location .\frontend
npm run dev
```

Open [http://127.0.0.1:5173/](http://127.0.0.1:5173/). Vite forwards API requests to the Python server on port 8787, or to the port configured with `PORT`.

## Install options

Use a local virtual environment even if Conda is installed:

```powershell
.\install-deepseek-ocr2.ps1 -UseVenv -DownloadModel
```

Choose a Conda environment name:

```powershell
.\install-deepseek-ocr2.ps1 -EnvName deepseek-ocr2 -DownloadModel
```

The installer uses PyTorch with CUDA 11.8 and SDPA attention. `-TryFlashAttn` is optional and experimental on Windows; it is not required for the default setup.

## OCR speed and output

The app uses a fast crop policy by default. For scans up to 1280 pixels on the long side, it uses the model's 1024-pixel global view without additional local tiles. Larger scans use the full crop path. This can speed up ordinary scanned pages, with some loss of detail on small print.

To restore the model's original crop behavior, set this environment variable before starting the server:

```powershell
$env:DEEPSEEK_OCR_FAST_CROP_MAX_SIDE = "0"
```

## Data and privacy

Uploaded files and project data are stored locally in `data/`. Model weights are stored in `models/`. Both directories are excluded from Git. The server listens on `127.0.0.1` by default; set `HOST` only when you need access from another device on a trusted network. Set `OCR_DATA_DIR` to choose a different data directory, `DEEPSEEK_MODEL_DIR` to use model weights stored elsewhere, or `PORT` to change the server port.

## Support

For a useful bug report, include your Windows version, GPU model, driver version, the file type, the error message, and the steps that reproduce the issue.
