param(
  [Parameter(Mandatory = $true)]
  [ValidateSet("build", "calibrate")]
  [string]$Mode,

  [Parameter(Mandatory = $true)]
  [string]$Config,

  [ValidateSet("quick", "advanced")]
  [string]$CalibrationMode = "quick",

  [string]$Plan,
  [string]$Output,
  [switch]$DryRun,
  [switch]$Resume,
  [switch]$PlacementOnly
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir

function Resolve-WindowsPython {
  $venvPython = Join-Path $RootDir ".venv-windows\Scripts\python.exe"
  if (Test-Path $venvPython) {
    return $venvPython
  }
  $py = Get-Command py.exe -ErrorAction SilentlyContinue
  if ($py) {
    return "py.exe"
  }
  $python = Get-Command python.exe -ErrorAction SilentlyContinue
  if ($python) {
    return "python.exe"
  }
  throw "No Windows Python interpreter found. Run scripts/setup_windows_venv.ps1 first."
}

$pythonExe = Resolve-WindowsPython
$args = @("-m", "windows_runner.main", $Mode, "--config", $Config)
if ($Mode -eq "calibrate") {
  $args += @("--mode", $CalibrationMode)
}
if ($Plan) {
  $args += @("--plan", $Plan)
}
if ($Output) {
  $args += @("--output", $Output)
}
if ($DryRun.IsPresent) {
  $args += "--dry-run"
}
if ($Resume.IsPresent) {
  $args += "--resume"
}
if ($PlacementOnly.IsPresent) {
  $args += "--placement-only"
}

Push-Location $RootDir
try {
  if ($pythonExe -eq "py.exe") {
    & py.exe @args
  } else {
    & $pythonExe @args
  }
  exit $LASTEXITCODE
} finally {
  Pop-Location
}
