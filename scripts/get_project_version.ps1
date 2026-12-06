$projectFile = Join-Path (Split-Path -Parent $PSScriptRoot) 'pyproject.toml'
$project = Get-Content -Raw -LiteralPath $projectFile
$match = [regex]::Match($project, '(?m)^version\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"')
if (-not $match.Success) { throw 'Application version is missing from pyproject.toml.' }
$match.Groups[1].Value
