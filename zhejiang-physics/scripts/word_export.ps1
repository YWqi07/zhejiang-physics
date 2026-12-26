param([Parameter(Mandatory=$true)][string]$Folder)
# Only process the freshly generated documents in the private staging directory.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$office = $null
$own = $false
try {
    $office = New-Object -ComObject Word.Application
    if ($office.Documents.Count -ne 0 -or $office.Visible) { throw 'Not an isolated instance of Word' }
    $own = $true
    $office.Visible = $false
    $office.DisplayAlerts = 0
    $office.AutomationSecurity = 3
    $docs = @(Get-ChildItem -LiteralPath $Folder -Filter '*.docx' -File)
    $stats = @()
    foreach ($file in $docs) {
        $doc = $null
        try {
            $doc = $office.Documents.Open($file.FullName, $false, $false, $false)
            if ($doc.ReadOnly -or $doc.ProtectionType -ne -1) {throw 'Read-only or protected document'}
            $doc.Repaginate()
            $pdf = [System.IO.Path]::ChangeExtension($file.FullName, '.pdf')
            $doc.ExportAsFixedFormat($pdf,17)
            $stats += [PSCustomObject]@{name=$file.Name; pages=$doc.ComputeStatistics(2); math=$doc.OMaths.Count; tables=$doc.Tables.Count}
            # Change only the in-memory copy AFTER exporting. Save to a separate temporary file.
            $probe = Join-Path $Folder ('edit-' + [guid]::NewGuid().ToString('N') + '.docx')
            $doc.Range(0,0).InsertBefore('EditProbe ')
            $doc.SaveAs2($probe,16,$false,'',$false)
            $doc.Close(0)
            $doc = $null
            $doc = $office.Documents.Open($probe,$false,$true,$false)
            if (-not $doc.Content.Text.StartsWith('EditProbe ')) {throw 'Word edit did not persist'}
        } finally {
            if ($null -ne $doc) { $doc.Close(0); [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc) }
        }
    }
    [PSCustomObject]@{engine=('Microsoft Word '+$office.Version);results=$stats} | ConvertTo-Json -Depth 4 -Compress
} finally {
    if ($null -ne $office) {
        if ($own) { $office.Quit(0) }
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($office)
    }
}

