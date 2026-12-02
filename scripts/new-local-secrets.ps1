# Creates the git-ignored local secrets for docker compose, from the repo root:
#   .\scripts\new-local-secrets.ps1
# - keys/jwt-private.pem + keys/jwt-public.pem: RSA 2048 key pair for user-svc's JWTs
# - .env: a copy of .env.example with every "change-me" replaced by a random value
# Existing files are never overwritten, and no secret is printed.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# openssl ships with Git for Windows (same commands as the user-svc README).
$openssl = "C:\Program Files\Git\usr\bin\openssl.exe"
if (-not (Test-Path $openssl)) { $openssl = "openssl" }

if (Test-Path keys/jwt-private.pem) {
    Write-Output "keys/jwt-private.pem exists, kept"
} else {
    New-Item -ItemType Directory -Force keys | Out-Null
    & $openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out keys/jwt-private.pem
    & $openssl pkey -in keys/jwt-private.pem -pubout -out keys/jwt-public.pem
    if ($LASTEXITCODE -ne 0) { throw "openssl failed" }
    Write-Output "keys/jwt-private.pem and keys/jwt-public.pem created"
}

if (Test-Path .env) {
    Write-Output ".env exists, kept"
} else {
    # A new GUID per line: 32 hex characters, safe inside connection URLs.
    $lines = Get-Content .env.example | ForEach-Object {
        if ($_ -match '^[A-Z_]+=change-me$') { $_ -replace 'change-me', [guid]::NewGuid().ToString("N") } else { $_ }
    }
    # UTF-8 without BOM and LF, so docker compose reads the first line correctly.
    [IO.File]::WriteAllText((Join-Path $root ".env"), (($lines -join "`n") + "`n"), (New-Object Text.UTF8Encoding $false))
    Write-Output ".env created with random passwords"
}
