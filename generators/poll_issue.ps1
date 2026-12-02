# Poll a GitHub issue for comments and print each new one exactly once.
#
# Why a file: the inline version of this loop failed to parse because a `while`
# block was piped into Tee-Object, which PowerShell rejects ("An empty pipe
# element is not allowed"), and the failure only surfaced as a job that exited 1
# with no polling done at all. A file also lets the loop survive a re-run.
#
# Prints only NEW comments (tracked by a small state file) so a long poll does not
# re-print the same body every interval.
param(
  [Parameter(Mandatory=$true)][string]$Repo,
  [Parameter(Mandatory=$true)][int]$Number,
  [int]$Minutes = 120,
  [int]$IntervalSeconds = 120
)
$ErrorActionPreference = "Continue"
$env:GH_PAGER = ""
$state = Join-Path $env:TEMP ("gh-issue-{0}-{1}.seen" -f ($Repo -replace '[\\/:]', '-'), $Number)
$seen = 0
if (Test-Path $state) { $seen = [int](Get-Content -Raw $state) }
$end = (Get-Date).AddMinutes($Minutes)
while ((Get-Date) -lt $end) {
  $n = & gh issue view $Number --repo $Repo --json comments --jq '.comments|length' 2>$null
  if (-not $n) { $n = 0 }
  $n = [int]$n
  if ($n -gt $seen) {
    $bodies = & gh issue view $Number --repo $Repo --json comments --jq '.comments[].body' 2>$null
    $all = @($bodies)
    for ($i = $seen; $i -lt $n; $i++) {
      Write-Output ("=== {0} new comment {1} on {2}#{3} ===" -f (Get-Date -f "HH:mm:ss"), ($i + 1), $Repo, $Number)
      if ($all.Count -gt $i) { Write-Output $all[$i] }
    }
    $seen = $n
    Set-Content -Path $state -Value $seen
  } else {
    Write-Output ("{0} no new comment (seen {1})" -f (Get-Date -f "HH:mm:ss"), $seen)
  }
  Start-Sleep -Seconds $IntervalSeconds
}