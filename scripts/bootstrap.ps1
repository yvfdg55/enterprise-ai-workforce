[CmdletBinding()]
param(
    [switch]$SkipDockerInstall,
    [switch]$SkipPaperclip,
    [switch]$SkipModelPull,
    [string]$OllamaModel = "qwen3:8b"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$EnvFile = Join-Path $Root ".env"
$PaperclipDir = if ($env:PAPERCLIP_DIR) { $env:PAPERCLIP_DIR } else { Join-Path $Root "paperclip" }

function Log([string]$Message) {
    Write-Host "`n[$(Get-Date -Format 'HH:mm:ss')] $Message"
}

function Require-Command([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "$Name is required but was not found."
    }
}

function Install-With-Winget([string]$Id) {
    Require-Command "winget"
    Log "Installing $Id with WinGet"
    winget install --id $Id --exact --source winget --accept-source-agreements --accept-package-agreements
}

function Ensure-Git {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Install-With-Winget "Git.Git"
    }
    Require-Command "git"
}

function Ensure-Docker {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        if ($SkipDockerInstall) {
            throw "Docker is missing and -SkipDockerInstall was specified."
        }
        Install-With-Winget "Docker.DockerDesktop"
    }

    Require-Command "docker"
    $dockerDesktop = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (Test-Path $dockerDesktop) {
        Start-Process -FilePath $dockerDesktop -ErrorAction SilentlyContinue
    }

    Log "Waiting for Docker Desktop"
    for ($i = 0; $i -lt 60; $i++) {
        if ((docker info 2>$null) -and (docker compose version 2>$null)) { return }
        Start-Sleep -Seconds 2
    }
    throw "Docker Desktop did not become ready. Start it and run this script again."
}

function Prepare-Environment {
    if (-not (Test-Path $EnvFile)) {
        Log "Creating local .env from .env.example"
        Copy-Item (Join-Path $Root ".env.example") $EnvFile
    } else {
        Log "Using existing local .env"
    }

    $content = Get-Content $EnvFile -Raw
    if ($content -match "APP_DB_PASSWORD=CHANGE_TO_LONG_RANDOM_SECRET") {
        $bytes = New-Object byte[] 32
        [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
        $password = [Convert]::ToHexString($bytes).ToLowerInvariant()
        $content = $content -replace "APP_DB_PASSWORD=.*", "APP_DB_PASSWORD=$password"
        [System.IO.File]::WriteAllText($EnvFile, $content)
        Log "Generated a local random database password"
    }

    Log "Local .env is ready; cloud API keys remain unchanged"
}

function Prepare-Paperclip {
    if ($SkipPaperclip) { Log "Skipping Paperclip clone"; return }
    if (Test-Path (Join-Path $PaperclipDir ".git")) {
        Log "Paperclip already exists; pulling latest changes"
        git -C $PaperclipDir pull --ff-only
    } elseif (Test-Path $PaperclipDir) {
        Write-Warning "$PaperclipDir exists but is not a Git clone; leaving it unchanged."
    } else {
        Log "Cloning Paperclip"
        git clone https://github.com/paperclipai/paperclip.git $PaperclipDir
    }
}

function Start-Services {
    Push-Location $Root
    try {
        Log "Validating Docker Compose configuration"
        docker compose --env-file $EnvFile config | Out-Null
        Log "Starting Enterprise AI Workforce services"
        docker compose --env-file $EnvFile up -d
        docker compose --env-file $EnvFile ps
    } finally {
        Pop-Location
    }
}

function Load-OllamaModel {
    if ($SkipModelPull) { Log "Skipping Ollama model download"; return }
    Log "Pulling Ollama model: $OllamaModel"
    docker exec eaw-ollama ollama pull $OllamaModel
    docker exec eaw-ollama ollama list
}

Log "Enterprise AI Workforce bootstrap started"
Ensure-Git
Ensure-Docker
Prepare-Environment
Prepare-Paperclip
Start-Services
Load-OllamaModel
Log "Bootstrap completed successfully"
Log "Run: docker exec -it eaw-ollama ollama run $OllamaModel"
