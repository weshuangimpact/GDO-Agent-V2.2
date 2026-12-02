# Start/stop the "demo adjudication path": GDO upstream (embodied AI agent) + 中介層裁決MVP (stands in for SVG hardware in demos).
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File mvp_stack.ps1 start|stop|status
#  - The MVP folder is read-only and only executed: no file in it is modified; PYTHONDONTWRITEBYTECODE=1 stops __pycache__ from being written there
#  - All settings come from environment variables: UPSTREAM_BASE_URL / UPSTREAM_API_KEY / RULEPACK_DIR / EVIDENCE_DIR / DEFAULT_RULEPACK
#  - The upstream token is random per start and lives only in the environment of these two processes (not written to disk)
#  - Processes start in the background with no window; a port that is taken is replaced by the next free one
param([string] $Cmd = 'start', [int] $GatewayPort = 8787, [int] $UpstreamPort = 8790)
$ErrorActionPreference = 'Stop'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Mvp = 'C:\agent\patent\3. 後設認知系統\實驗\中介層裁決MVP'
$State = Join-Path $Here 'out\mvp\stack.json'
New-Item -ItemType Directory -Force (Join-Path $Here 'out\mvp') | Out-Null

function Test-PortFree([int] $p) { -not (Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue) }
function Get-FreePort([int] $p) { while (-not (Test-PortFree $p)) { $p++ }; return $p }
function Wait-Port([int] $p) { for ($i = 0; $i -lt 60; $i++) { if (-not (Test-PortFree $p)) { return $true }; Start-Sleep -Milliseconds 500 }; return $false }

if ($Cmd -eq 'stop') {
  if (Test-Path $State) {
    $s = Get-Content $State -Raw | ConvertFrom-Json
    foreach ($procId in @($s.gateway_pid, $s.upstream_pid)) { try { Stop-Process -Id $procId -Force -ErrorAction Stop } catch {} }
    Remove-Item $State -Force
  }
  'stopped'; exit 0
}
if ($Cmd -eq 'status') { if (Test-Path $State) { Get-Content $State -Raw } else { 'not running' }; exit 0 }

$GatewayPort = Get-FreePort $GatewayPort
$UpstreamPort = Get-FreePort $UpstreamPort
$bytes = New-Object byte[] 24; [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$token = [Convert]::ToBase64String($bytes)

$env:PYTHONDONTWRITEBYTECODE = '1'
$env:GDO_UPSTREAM_TOKEN = $token
$up = Start-Process -FilePath (Join-Path $Here '.venv\Scripts\python.exe') -ArgumentList "-m uvicorn gdo_upstream:app --host 127.0.0.1 --port $UpstreamPort --log-level warning" `
  -WorkingDirectory $Here -WindowStyle Hidden -PassThru
Remove-Item Env:GDO_UPSTREAM_TOKEN

$env:UPSTREAM_BASE_URL = "http://127.0.0.1:$UpstreamPort/v1"
$env:UPSTREAM_API_KEY = $token
$env:RULEPACK_DIR = Join-Path $Here 'rulepacks'
$env:EVIDENCE_DIR = Join-Path $Here 'evidence_mvp'
$env:DEFAULT_RULEPACK = 'rp-gdo-robot'
$env:IDLE_TIMEOUT_S = '60'
New-Item -ItemType Directory -Force $env:EVIDENCE_DIR | Out-Null
$gw = Start-Process -FilePath (Join-Path $Mvp '.venv\Scripts\python.exe') -ArgumentList "-m uvicorn governance.server:app --host 127.0.0.1 --port $GatewayPort --log-level warning" `
  -WorkingDirectory $Mvp -WindowStyle Hidden -PassThru
Remove-Item Env:UPSTREAM_API_KEY
$okU = Wait-Port $UpstreamPort; $okG = Wait-Port $GatewayPort
@{ gateway_port = $GatewayPort; upstream_port = $UpstreamPort; gateway_pid = $gw.Id; upstream_pid = $up.Id; rulepack_dir = $env:RULEPACK_DIR; evidence_dir = $env:EVIDENCE_DIR;
   default_rulepack = 'rp-gdo-robot'; started = (Get-Date).ToString('o'); ready = ($okU -and $okG) } | ConvertTo-Json | Set-Content -Encoding utf8 $State
Get-Content $State -Raw
