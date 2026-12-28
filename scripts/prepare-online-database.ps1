# Prepares the database of the online demo: tables, the limited user, and the demo papers.
# See docs/DEPLOYMENT.md. Your connection string is not shown, saved or sent anywhere else.
#
#   .\scripts\prepare-online-database.ps1              the first time
#   .\scripts\prepare-online-database.ps1 -OnlyPapers  later, to replace the demo papers

param(
    [switch]$OnlyPapers,
    [string]$Papers = "storage\demo.zip"
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
if (-not (Test-Path $Papers)) { throw "The file $Papers is missing. See docs/DEPLOYMENT.md." }

function New-Secret {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [Convert]::ToBase64String($bytes) -replace '[+/=]', 'x'
}

function Copy-Settings([string]$Settings) {
    # Copying anything else, even a screenshot, replaces them. So they can be copied again.
    do {
        Set-Clipboard $Settings
        $answer = Read-Host "   Press Enter when they are pasted, or type C and Enter to copy them again"
    } while ($answer.Trim() -eq "c")
}

$typed = Read-Host "Paste the connection string of your Neon database (it stays hidden)" -AsSecureString
$address = [Runtime.InteropServices.Marshal]::PtrToStringBSTR(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($typed)
)
if ($address -notmatch '^\W*(?:psql\W+)?postgres(?:ql)?://([^:]+):([^@]+)@([^/:?]+)(?::\d+)?/([^?\s''"]+)') {
    throw "This does not look like a connection string. It starts with postgresql://"
}

$names = "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_HOST", "POSTGRES_DB", "APP_DB_PASSWORD"
try {
    $env:POSTGRES_USER = [uri]::UnescapeDataString($Matches[1])
    $env:POSTGRES_PASSWORD = [uri]::UnescapeDataString($Matches[2])
    # The "pooler" shares connections between users, which our row rules do not allow.
    $env:POSTGRES_HOST = $Matches[3] -replace '-pooler(?=\.)', ''
    $env:POSTGRES_DB = $Matches[4]
    $onlineHost = $env:POSTGRES_HOST
    $database = $env:POSTGRES_DB

    $steps = "alembic upgrade head && python -m app.demo.data import /demo.zip"
    if (-not $OnlyPapers) {
        $env:APP_DB_PASSWORD = New-Secret
        $appPassword = $env:APP_DB_PASSWORD
        $steps = "python -m app.infrastructure.provision && $steps"
    }

    docker compose build migrator
    if ($LASTEXITCODE) { throw "The image could not be built." }
    # "-e NAME" without a value: so the passwords are not part of the command.
    $options = $names | Where-Object { Test-Path "env:$_" } | ForEach-Object { "-e", $_ }
    docker run --rm @options -e POSTGRES_CONNECT_TIMEOUT=30 -e POSTGRES_TLS=true `
        -v "$((Resolve-Path $Papers).Path):/demo.zip:ro" `
        paperlens-app-migrator sh -c $steps
    if ($LASTEXITCODE) { throw "The database could not be prepared." }
}
finally {
    $names | ForEach-Object { Remove-Item "env:$_" -ErrorAction SilentlyContinue }
}

Write-Host ""
Write-Host "The database is ready." -ForegroundColor Green
if ($OnlyPapers) { return }

$groqKey = [Environment]::GetEnvironmentVariable("GROQ_API_KEY", "User")
if (-not $groqKey) { $groqKey = "PASTE_YOUR_GROQ_KEY_HERE" }
$proxySecret = New-Secret
$site = Read-Host "Name you want for the website at Vercel, such as paperlens-ai"
$backendSettings = @"
DEMO_MODE=true
PROXY_SECRET=$proxySecret
JWT_SECRET=$(New-Secret)
WEB_ORIGINS=https://$site.vercel.app
POSTGRES_HOST=$onlineHost
POSTGRES_DB=$database
POSTGRES_USER=app_runtime
POSTGRES_PASSWORD=$appPassword
POSTGRES_TLS=true
POSTGRES_CONNECT_TIMEOUT=15
SEARCH_MODELS_DIR=models
GROQ_API_KEY=$groqKey
"@
Write-Host ""
Write-Host "1. The settings of the BACKEND are in your clipboard now. They contain secrets, so paste"
Write-Host "   them only at Vercel: Environment Variables, click the first Key field, Ctrl+V."
Copy-Settings $backendSettings
$api = Read-Host "2. Address of the backend that Vercel shows, such as https://paperlens-api.vercel.app"
$websiteSettings = @"
NEXT_PUBLIC_DEMO=1
PROXY_SECRET=$proxySecret
API_INTERNAL_URL=$($api.Trim().TrimEnd('/'))
"@
Write-Host "   The settings of the WEBSITE are in your clipboard now. Paste them the same way."
Copy-Settings $websiteSettings
Set-Clipboard " "
