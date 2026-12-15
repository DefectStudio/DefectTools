#requires -Version 5.1
[CmdletBinding()]
param([string]$Updater = '', [string]$ScratchRoot = '')
$ErrorActionPreference = 'Stop'
if (!$Updater) { $Updater = Join-Path (Split-Path -Parent $PSScriptRoot) 'UpdateQuickWidgetTools.ps1' }
if ([string]::IsNullOrWhiteSpace($ScratchRoot)) {
    $ScratchRoot = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'DefectStudio\QuickWidgetToolsUpdater-gui-tests'
}
if (-not ($ScratchRoot -match '^[A-Za-z]:[\\/]' -or $ScratchRoot -match '^\\\\[^\\/]+[\\/][^\\/]+(?:[\\/]|$)')) { throw 'ScratchRoot must be an absolute path.' }
$ScratchRoot = [IO.Path]::GetFullPath($ScratchRoot).TrimEnd('\')
$runRoot = Join-Path $ScratchRoot ([DateTime]::Now.ToString('yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $runRoot -Force | Out-Null
$env:TEMP = $runRoot; $env:TMP = $runRoot
$fixture = Join-Path $runRoot 'Project With Spaces\Fixture.uproject'
$otherFixture = Join-Path $runRoot 'Other Project\Other.uproject'
$cache = Join-Path $runRoot 'cache'
New-Item -ItemType Directory -Path (Split-Path -Parent $fixture),(Split-Path -Parent $otherFixture),$cache -Force | Out-Null
[IO.File]::WriteAllText($fixture,'{"FileVersion":3,"EngineAssociation":"5.9"}')
[IO.File]::WriteAllText($otherFixture,'{"FileVersion":3,"EngineAssociation":"5.8"}')
[IO.File]::WriteAllText((Join-Path $cache 'last-project.txt'),$fixture)
# Run the instrumented updater from the same relative layout as a real checkout.
$checkout = Join-Path $runRoot 'Tools Checkout'
$heroes = @{ '5.8'='DefectToolsDev\DefectToolsDev.uproject'; '5.9'='DefectToolsDev59\defecttoolsdev.uproject' }
foreach ($version in $heroes.Keys) {
    $project = Join-Path (Join-Path $checkout 'Unreal') $heroes[$version]
    $plugin = Join-Path (Split-Path -Parent $project) 'Plugins\QuickWidgetTools'
    New-Item -ItemType Directory -Path $plugin -Force | Out-Null
    [IO.File]::WriteAllText($project,('{"FileVersion":3,"EngineAssociation":"' + $version + '"}'))
    [IO.File]::WriteAllText((Join-Path $plugin 'QuickWidgetTools.uplugin'),('{"FileVersion":3,"EngineVersion":"' + $version + '.0"}'))
}
$body = @'
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class QwtPickerTest {
    private delegate bool EnumProc(IntPtr hwnd, IntPtr data);
    [DllImport("kernel32.dll")] private static extern uint GetCurrentThreadId();
    [DllImport("user32.dll")] private static extern bool EnumThreadWindows(uint thread, EnumProc callback, IntPtr data);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] private static extern int GetWindowText(IntPtr hwnd, StringBuilder title, int count);
    [DllImport("user32.dll")] private static extern bool PostMessage(IntPtr hwnd, uint msg, IntPtr w, IntPtr l);
    public static bool CancelOwnPicker() {
        bool found = false;
        EnumThreadWindows(GetCurrentThreadId(), delegate(IntPtr hwnd, IntPtr data) {
            StringBuilder title = new StringBuilder(512); GetWindowText(hwnd, title, title.Capacity);
            if (title.ToString() == "Choose Unreal project") {
                found = true; PostMessage(hwnd, 0x0010, IntPtr.Zero, IntPtr.Zero);
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
"@
$cases = @()
$pickerTimer = New-Object Windows.Forms.Timer
$pickerTimer.Interval = 150
$pickerTimer.Add_Tick({ if ([QwtPickerTest]::CancelOwnPicker()) { $script:pickerSeen = $true; $pickerTimer.Stop() } })
$form.Show(); [Windows.Forms.Application]::DoEvents()
try {
    $hero58 = Join-Path '__CHECKOUT__' 'Unreal\DefectToolsDev\Plugins\QuickWidgetTools'
    $hero59 = Join-Path '__CHECKOUT__' 'Unreal\DefectToolsDev59\Plugins\QuickWidgetTools'
    if ($SourcePlugin) {
        if ($heroPicker.Enabled -or !$log.Text.Contains($hero59)) { throw 'The custom source was not fixed to the supplied plugin.' }
        return
    }
    if (!$heroPicker.Enabled -or $heroPicker.Items.Count -ne 3 -or $heroPicker.SelectedIndex -ne 0) { throw 'Expected Auto, 5.8 and 5.9 hero choices with Auto selected.' }
    if ($address.Text -ne '__FIXTURE__' -or !$log.Text.Contains($hero59)) { throw ('Auto did not match the remembered 5.9 project. ' + $log.Text) }
    $cases += [pscustomobject]@{Input='Remembered 5.9 project';Hero='Auto';Source=$hero59}
    $address.Text = '"__OTHER__"'
    if (!$log.Text.Contains($hero58)) { throw ('Auto did not switch to the typed 5.8 project. ' + $log.Text) }
    $heroPicker.SelectedIndex = 1
    if (!$log.Text.Contains($hero58)) { throw 'Explicit 5.8 preview failed.' }
    $cases += [pscustomobject]@{Input='Typed 5.8 project';Hero='Auto and 5.8';Source=$hero58}
    $address.Text = '__FOLDER__'
    $install.PerformClick()
    if ($status.Text -ne 'Error' -or $script:workerProcess -or !$log.Text.Contains('5.8') -or !$log.Text.Contains('5.9')) { throw ('Mismatched hero was not refused before starting a worker. ' + $log.Text) }
    $cases += [pscustomobject]@{Input='5.9 folder';Hero='5.8';WorkerStarted=$false}
    $heroPicker.SelectedIndex = 2
    if (!$log.Text.Contains($hero59)) { throw ('Explicit 5.9 preview failed. ' + $log.Text) }
    $cases += [pscustomobject]@{Input='5.9 folder';Hero='5.9';Source=$hero59}
    $heroPicker.SelectedIndex = 0
    foreach ($value in @('', '   ', '""', '__FOLDER__', '"__FIXTURE__"')) {
        $address.Text = $value; $status.Text = 'Ready'; $script:pickerSeen = $false
        $pickerTimer.Start()
        try { $browse.PerformClick() } finally { $pickerTimer.Stop() }
        [Windows.Forms.Application]::DoEvents()
        if (!$script:pickerSeen) { throw ('The real picker did not open for input: [' + $value + ']. ' + $log.Text) }
        if ($status.Text -eq 'Error' -or $address.Text -ne $value -or !$browse.Enabled -or !$install.Enabled) { throw 'Browse cancellation left the GUI in the wrong state.' }
        $cases += [pscustomobject]@{Input=$value;PickerOpened=$true;Cancelled=$true;GuiUsable=$true}
    }
    $address.Text = ''; $status.Text = 'Ready'; $install.PerformClick()
    if ($status.Text -ne 'Error' -or !$log.Text.Contains('Choose an existing .uproject file.') -or $script:workerProcess) { throw 'Empty INSTALL did not give the expected friendly validation message.' }
    $cases += [pscustomobject]@{Input='Empty INSTALL';FriendlyError=$true;WorkerStarted=$false}
    [pscustomobject]@{Passed=$cases.Count;Failed=0;Results=$cases} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath '__REPORT__' -Encoding UTF8
} finally { $pickerTimer.Dispose(); $form.Close(); $timer.Dispose(); $form.Dispose() }
'@
$body = $body.Replace('__FOLDER__',(Split-Path -Parent $fixture).Replace("'","''")).Replace('__FIXTURE__',$fixture.Replace("'","''")).Replace('__REPORT__',(Join-Path $runRoot 'summary.json').Replace("'","''"))
$body = $body.Replace('__CHECKOUT__',$checkout.Replace("'","''")).Replace('__OTHER__',$otherFixture.Replace("'","''"))
$scriptText = [IO.File]::ReadAllText($Updater)
$entry = 'try { [void]$form.ShowDialog() } finally { $timer.Dispose(); $form.Dispose() }'
if (!$scriptText.Contains($entry)) { throw 'GUI test entry point missing.' }
$hostFile = Join-Path $checkout 'src\portable_pipe_tools\unreal_plugin_updater\GuiTestHost.ps1'
New-Item -ItemType Directory -Path (Split-Path -Parent $hostFile) -Force | Out-Null
[IO.File]::WriteAllText($hostFile,$scriptText.Replace($entry,$body),[Text.UTF8Encoding]::new($false))
$start = New-Object Diagnostics.ProcessStartInfo
$start.FileName = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$start.Arguments = '-NoProfile -ExecutionPolicy Bypass -STA -File "' + $hostFile + '" -CacheDirectory "' + $cache + '"'
$start.UseShellExecute = $false; $start.CreateNoWindow = $true; $start.WindowStyle = 'Hidden'
$start.RedirectStandardOutput = $true; $start.RedirectStandardError = $true
foreach ($custom in @($false, $true)) {
    if ($custom) { $start.Arguments += ' -SourcePlugin "' + (Join-Path $checkout 'Unreal\DefectToolsDev59\Plugins\QuickWidgetTools') + '"' }
    $process = [Diagnostics.Process]::Start($start)
    $stdout = $process.StandardOutput.ReadToEndAsync(); $stderr = $process.StandardError.ReadToEndAsync()
    if (!$process.WaitForExit(30000)) { $process.Kill(); $process.WaitForExit(); throw ('GUI test timed out; only its own test process was stopped. Files: ' + $runRoot) }
    $exitCode = $process.ExitCode; $process.Dispose()
    if ($exitCode) { throw ($stdout.Result + $stderr.Result) }
}
Get-Content -LiteralPath (Join-Path $runRoot 'summary.json') -Raw
