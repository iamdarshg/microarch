# JLCPCB component search helper -> returns LCSC C-code, MPN, price ladder, stock, package.
# Usage: . .\jlc.ps1 ; Search-Jlc 'FUSB302' | Format-Table
# NOTE: prices are USD from JLCPCB's own component library mirror. LCSC retail may differ.
param()

$UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'

function Search-Jlc {
    param(
        [Parameter(Mandatory = $true)][string]$Keyword,
        [int]$PageSize = 30,
        [int]$Page = 1
    )
    $body = @{ keyword = $Keyword; currentPage = $Page; pageSize = $PageSize } | ConvertTo-Json
    $url = 'https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList'
    try {
        $r = Invoke-WebRequest -Uri $url -Method POST -Body $body -ContentType 'application/json' `
            -UseBasicParsing -TimeoutSec 40 `
            -Headers @{ 'User-Agent' = $UA; 'Referer' = 'https://jlcpcb.com/' }
    }
    catch {
        Write-Error "search failed for '$Keyword': $($_.Exception.Message)"
        return
    }
    $j = $r.Content | ConvertFrom-Json
    $list = $j.data.componentPageInfo.list
    if (-not $list) { Write-Warning "no results for '$Keyword'"; return }
    foreach ($c in $list) {
        # Use the API's own fields. `componentCode` IS the LCSC code ("C25744");
        # `urlSuffix` ends with it ("26487-0402WGF1002TCE/C25744"). The original
        # code scraped lcscGoodsUrl with a case-INSENSITIVE regex, which matched
        # the lowercase package slug in that URL ("c0402", "c0603") and produced
        # an LCSC column that looked populated while no part was behind it - 16
        # BOM lines were "priced" that way. Regexes are a last resort here.
        $lcsc = "$($c.componentCode)".Trim().ToUpper()
        if ($lcsc -notmatch '^C\d{4,9}$' -and "$($c.urlSuffix)" -match '/(C\d{4,9})$') {
            $lcsc = $matches[1]
        }
        if ($lcsc -notmatch '^C\d{4,9}$') { $lcsc = '' }
        # cheapest tier at qty 1, and tier at 100
        $p1 = ($c.componentPrices | Where-Object { $_.startNumber -le 1 -and ($_.endNumber -ge 1 -or $_.endNumber -eq -1) } | Select-Object -First 1).productPrice
        $p100 = ($c.componentPrices | Where-Object { $_.startNumber -le 100 -and ($_.endNumber -ge 100 -or $_.endNumber -eq -1) } | Select-Object -First 1).productPrice
        [pscustomobject]@{
            LCSC     = $lcsc
            MPN      = $c.componentModelEn
            Mfr      = $c.componentBrandEn
            Package  = $c.componentSpecificationEn
            Stock    = $c.stockCount
            USD1     = if ($p1) { [math]::Round([double]$p1, 4) } else { $null }
            USD100   = if ($p100) { [math]::Round([double]$p100, 4) } else { $null }
            Type     = $c.componentTypeEn
            Desc     = $c.erpComponentName
        }
    }
}

function Get-JlcByCode {
    param([Parameter(Mandatory = $true)][string]$Code)
    $r = Search-Jlc -Keyword $Code -PageSize 10
    $r | Where-Object { $_.LCSC -eq $Code }
}

function Show-Jlc {
    param([Parameter(Mandatory = $true)][string]$Keyword, [int]$PageSize = 30)
    Search-Jlc -Keyword $Keyword -PageSize $PageSize |
        Sort-Object { if ($_.USD1) { $_.USD1 } else { 9999 } } |
        Format-Table LCSC, MPN, Mfr, Package, Stock, USD1, USD100 -AutoSize |
        Out-String -Width 220
}
