[CmdletBinding()]
param(
    [switch]$CreateTag
)

$ErrorActionPreference = 'Stop'

$tags = @(git tag --list 'v*' | Where-Object { $_ -match '^v\d+\.\d+\.\d+$' } | Sort-Object { [version]($_.Substring(1)) } -Descending)
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read Git tags.'
}

$latestTag = if ($tags.Count -gt 0) { $tags[0] } else { $null }
$range = if ($latestTag) { "$latestTag..HEAD" } else { 'HEAD' }
$commitText = (git log --format='%s%n%b' $range) -join "`n"
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read commit history.'
}
if ([string]::IsNullOrWhiteSpace($commitText)) {
    throw 'There are no commits to release since the latest version tag.'
}

$headers = @([regex]::Matches($commitText, '(?m)^[a-z]+(?:\([^)]+\))?(!)?:'))
$hasBreakingHeader = $false
foreach ($header in $headers) {
    if ($header.Groups[1].Success) {
        $hasBreakingHeader = $true
        break
    }
}
$hasBreakingChange = ($commitText -match '(?m)^BREAKING CHANGE:') -or $hasBreakingHeader
$hasFeature = $commitText -match '(?m)^feat(?:\([^)]+\))?:'
$hasPatch = $commitText -match '(?m)^(?:fix|perf)(?:\([^)]+\))?:'

if (-not ($hasBreakingChange -or $hasFeature -or $hasPatch)) {
    throw 'No releasable commits found. Use feat:, fix:, perf:, or mark a breaking change with ! or BREAKING CHANGE:.'
}

$base = if ($latestTag) { [version]$latestTag.Substring(1) } else { [version]'0.0.0' }
if ($hasBreakingChange) {
    $next = [version]::new($base.Major + 1, 0, 0)
} elseif ($hasFeature) {
    $next = [version]::new($base.Major, $base.Minor + 1, 0)
} else {
    $next = [version]::new($base.Major, $base.Minor, $base.Build + 1)
}

$tag = "v$next"
if ($tags -contains $tag) {
    throw "Tag $tag already exists."
}

if ($CreateTag) {
    if ((git status --porcelain) -join "`n") {
        throw 'Commit or stash working tree changes before creating a release tag.'
    }
    git tag --annotate $tag --message "Release $tag" HEAD
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create tag $tag."
    }
}

Write-Output $tag
