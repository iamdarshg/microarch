# Resolve LCSC product detail (name, mfr, package, price, stock, datasheet PDF) for a list of C-codes,
# then download each datasheet and verify size > 20 KB.
# Usage: .\grab.ps1 -Codes C499918,C910544 -Prefixed
param(
    [string[]]$Codes = @(),
    [switch]$DownloadOnly
)

$UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'
$Root = 'D:\CodeProjects\small-board\research\io'
$DsDir = Join-Path $Root 'datasheets'
New-Item -ItemType Directory -Force -Path $DsDir | Out-Null
$Results = @()

function Get-LcscDetail {
    param([string]$Code)
    $u = "https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=$Code"
    try {
        $r = Invoke-WebRequest -Uri $u -UseBasicParsing -TimeoutSec 40 -Headers @{ 'User-Agent' = $UA; 'Referer' = 'https://www.lcsc.com/' }
        $j = ($r.Content | ConvertFrom-Json)
        if ($j.code -ne 200) { return $null }
        return $j.result
    }
    catch { Write-Warning "detail failed $Code : $($_.Exception.Message)"; return $null }
}

foreach ($code in $Codes) {
    $d = Get-LcscDetail -Code $code
    if (-not $d) { Write-Warning "no detail for $code"; continue }
    $p1 = ($d.productPriceList | Where-Object { $_.ladder -eq 1 } | Select-Object -First 1).usdPrice
    $obj = [pscustomobject]@{
        LCSC    = $d.productCode
        MPN     = $d.productModel
        Mfr     = $d.brandNameEn
        Package = $d.encapStandard
        Stock   = $d.stockNumber
        USD1    = $p1
        Desc    = $d.productIntroEn
        Pdf     = $d.pdfUrl
    }
    $Results += $obj
    if ($DownloadOnly) { continue }
    if ($d.pdfUrl) {
        $safeMpn = ($d.productModel -replace '[^\w\-\.]', '_')
        $safeMfr = ($d.brandNameEn -replace '[^\w]', '')
        $fname = $d.productCode + '_' + $safeMfr + '_' + $safeMpn + '.pdf'
        $out = Join-Path $DsDir $fname
        if (Test-Path $out) {
            $len = (Get-Item $out).Length
            Write-Output ("SKIP  {0} exists {1} bytes" -f $d.productCode, $len)
            continue
        }
        try {
            Invoke-WebRequest -Uri $d.pdfUrl -OutFile $out -UseBasicParsing -TimeoutSec 90 `
                -Headers @{ 'User-Agent' = $UA; 'Referer' = 'https://www.lcsc.com/' }
            $len = (Get-Item $out).Length
            $verdict = if ($len -gt 20480) { 'OK' } else { 'SMALL!' }
            Write-Output ("{0,-6} {1,10} bytes  {2}" -f $verdict, $len, (Split-Path $out -Leaf))
        }
        catch { Write-Warning "pdf failed $code : $($_.Exception.Message)" }
    }
    else { Write-Warning "no pdfUrl for $code" }
}

$Results | Format-Table LCSC, MPN, Mfr, Package, Stock, USD1 -AutoSize | Out-String -Width 200
$Results | Export-Csv -Path (Join-Path $Root 'lcsc_lookup.csv') -NoTypeInformation -Encoding utf8
