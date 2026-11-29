param(
    [Parameter(Mandatory=$true)][string]$InputPptx,
    [Parameter(Mandatory=$true)][string]$OutputPdf,
    [Parameter(Mandatory=$true)][string]$MetricsJson
)

# Stage on the Windows filesystem so Office need not open the WSL UNC directly.
$ErrorActionPreference = 'Stop'
$stage = Join-Path $env:TEMP ('bb8-deck-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $stage
$existing = @(Get-Process -Name POWERPNT -ErrorAction SilentlyContinue).Count -gt 0
$app = $null
$deck = $null
try {
    $inputCopy = Join-Path $stage 'walkthrough.pptx'
    $pdfCopy = Join-Path $stage 'walkthrough.pdf'
    Copy-Item -LiteralPath $InputPptx -Destination $inputCopy
    $app = New-Object -ComObject PowerPoint.Application
    # Read-only, not untitled, no window. Do not save the deck from COM.
    $deck = $app.Presentations.Open($inputCopy, -1, 0, 0)
    $deck.SaveAs($pdfCopy, 32) # ppSaveAsPDF
    $pages = foreach ($slide in $deck.Slides) {
        $boxes = foreach ($shape in $slide.Shapes) {
            if ($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1) {
                $range = $shape.TextFrame2.TextRange
                @{
                    name = $shape.Name
                    bounds = @($range.BoundLeft, $range.BoundTop,
                                ($range.BoundLeft + $range.BoundWidth),
                                ($range.BoundTop + $range.BoundHeight))
                }
            }
        }
        @{ id = $slide.SlideIndex; text = @($boxes) }
    }
    $result = @{
        renderer = 'Microsoft PowerPoint ' + $app.Version
        width = $deck.PageSetup.SlideWidth
        height = $deck.PageSetup.SlideHeight
        slides = @($pages)
    } | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($MetricsJson, $result, (New-Object Text.UTF8Encoding($false)))
    Copy-Item -LiteralPath $pdfCopy -Destination $OutputPdf -Force
} finally {
    if ($null -ne $deck) { $deck.Close() }
    if ($null -ne $app -and -not $existing) {
        if ($app.Presentations.Count -eq 0) { $app.Quit() }
    }
    Remove-Item -LiteralPath $stage -Recurse -Force
}
