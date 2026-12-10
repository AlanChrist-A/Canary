# Canary daily live run on this laptop (ADR 0017). Task Scheduler "Canary daily" starts it at 07:00 IST, Tue-Sat,
# or as soon as the laptop is on if 07:00 was missed. GitHub Actions takes over once the catalog is on R2.
$ErrorActionPreference = "Continue"  # keep going so the log and the commit still happen
Set-Location (Split-Path $PSScriptRoot -Parent)  # the repo folder
New-Item -ItemType Directory -Force .local | Out-Null  # git-ignored tool folder
$log = ".local\daily.log"  # run log
"=== $(Get-Date -Format s)" | Out-File $log -Append -Encoding utf8  # when this run started
uv run canary daily 2>&1 | Out-File $log -Append -Encoding utf8  # fetch, build, score, seal, alert
$code = $LASTEXITCODE  # 0 = ok, 1 = failed (an issue was opened, or logged in .local\alerts.log)
$paths = @("docs/results/live", "docs/results/live_record.md")  # public results only
git add $paths 2>&1 | Out-File $log -Append -Encoding utf8  # stage them
git diff --cached --quiet -- $paths  # anything new?
if ($LASTEXITCODE -ne 0) {  # yes: commit only these paths, as you
    git -c user.name=AlanChrist-A -c user.email=alanchrist@student.tce.edu commit -m "live: daily run $(Get-Date -Format yyyy-MM-dd)" -- $paths 2>&1 | Out-File $log -Append -Encoding utf8  # commit, logged
    git push 2>&1 | Out-File $log -Append -Encoding utf8  # publish the sealed forecast
}
exit $code  # Task Scheduler shows the result
