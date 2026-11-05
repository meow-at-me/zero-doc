param([Parameter(Mandatory=$true)][string]$Directory)
$ErrorActionPreference='Stop'
$folder=(Resolve-Path -LiteralPath $Directory).Path
$wordApp=New-Object -ComObject Word.Application
$wordApp.Visible=$false
$wordApp.DisplayAlerts=0
$wordApp.AutomationSecurity=3
try {
  foreach ($name in @('original','reference_form','formatted')) {
    $inputFile=Join-Path $folder ($name+'.docx')
    $pdfFile=Join-Path $folder ($name+'.pdf')
    $doc=$wordApp.Documents.Open($inputFile,$false,$true,$false)
    try {
      $doc.Repaginate()
      $pages=$doc.ComputeStatistics(2)
      $doc.ExportAsFixedFormat($pdfFile,17)
      [pscustomobject]@{file=$name; pages=$pages; word_version=$wordApp.Version}
    } finally { $doc.Close(0) }
  }
} finally { $wordApp.Quit() }
