<#
Installs, updates or removes the NVDA Screen Reader add-on for Kodi, from outside Kodi.
Everything it says goes through standard Windows message boxes, which NVDA reads.

  -Quiet      no dialogs: messages go to the console, questions take the safe answer
  -Uninstall  removes the add-on (its settings only after asking, never with -Quiet)
  -KodiPath   folder of kodi.exe (needed for a portable Kodi)
  -DataPath   Kodi data folder, the one holding "addons" and "userdata"
  -Language   'it' or 'en'; by default the language of Windows
Exit codes: 0 done, 1 error, 2 cancelled, 3 Kodi is running (only with -Quiet).

Kodi keeps an add-on that was merely copied disabled until somebody enables it. The "installed" table of the
add-on database decides, so the script sets it there while Kodi is closed, creating the database when Kodi was
never started. The file version is 33 (Kodi 19 to 21); a newer Kodi migrates it.
#>
[CmdletBinding()]
param([switch]$Quiet, [switch]$Uninstall, [string]$KodiPath, [string]$DataPath, [ValidateSet('it', 'en')][string]$Language)

$ErrorActionPreference = 'Stop'
$AddonId = 'service.nvda.screenreader'
$MinimumKodi = 19
if (-not $Language) { $Language = if ((Get-UICulture).TwoLetterISOLanguageName -eq 'it') { 'it' } else { 'en' } }

$Texts = @{
    Title         = @('NVDA per Kodi', 'NVDA for Kodi')
    NotX64        = @('Serve Windows a 64 bit. Non è stato modificato nulla.', 'Windows 64-bit is required. Nothing was changed.')
    NoSource      = @("Accanto a questo programma manca la cartella {0}, oppure è incompleta. Estrai tutto il contenuto del file ZIP in una cartella e riprova.", "The folder {0} next to this program is missing or incomplete. Extract the whole ZIP file to a folder and try again.")
    NoKodi        = @("Kodi non è stato trovato. Installa Kodi 19 o successivo e riprova.`n`nSe usi un Kodi portatile, avvia Installa.cmd da un prompt dei comandi aggiungendo -KodiPath e la cartella di Kodi.", "Kodi was not found. Install Kodi 19 or later and try again.`n`nFor a portable Kodi, run Installa.cmd from a command prompt, adding -KodiPath and the Kodi folder.")
    OldKodi       = @('È installato Kodi {0}, ma serve la versione 19 o successiva. Aggiorna Kodi e riprova. Non è stato modificato nulla.', 'Kodi {0} is installed, but version 19 or later is required. Update Kodi and try again. Nothing was changed.')
    Kodi32        = @('È installata la versione a 32 bit di Kodi, ma serve quella a 64 bit. Non è stato modificato nulla.', 'The 32-bit version of Kodi is installed, but the 64-bit one is required. Nothing was changed.')
    NoNvda        = @("NVDA non risulta installato su questo computer. Senza NVDA in esecuzione Kodi resterà muto.`n`nVuoi continuare lo stesso?", "NVDA does not seem to be installed on this computer. Kodi will stay silent unless NVDA is running.`n`nDo you want to continue anyway?")
    ConfirmNew    = @("Verrà installato in Kodi il supporto per NVDA, versione {0}.`n`nVuoi continuare?", "NVDA support version {0} will be installed in Kodi.`n`nDo you want to continue?")
    ConfirmUpdate = @("Il supporto per NVDA è già installato in Kodi, versione {1}. Verrà sostituito con la versione {0}. Le tue impostazioni saranno conservate.`n`nVuoi continuare?", "NVDA support version {1} is already installed in Kodi. It will be replaced with version {0}. Your settings will be kept.`n`nDo you want to continue?")
    ConfirmRemove = @("Il supporto per NVDA verrà rimosso da Kodi, che non parlerà più.`n`nVuoi continuare?", "NVDA support will be removed from Kodi, which will no longer speak.`n`nDo you want to continue?")
    AskSettings   = @("Vuoi eliminare anche le impostazioni del supporto per NVDA? Non si potranno recuperare.`n`nScegli No per conservarle in vista di una nuova installazione.", "Do you also want to delete the settings of NVDA support? They cannot be recovered.`n`nChoose No to keep them for a future installation.")
    Running       = @("Kodi è in esecuzione. Passa alla finestra di Kodi e chiudilo con Alt+F4, poi torna qui e scegli Riprova.", 'Kodi is running. Switch to the Kodi window and close it with Alt+F4, then come back here and choose Retry.')
    RunningQuiet  = @('Kodi è in esecuzione. Chiudilo e riprova. Non è stato modificato nulla.', 'Kodi is running. Close it and try again. Nothing was changed.')
    Installed     = @("Installazione riuscita. Il supporto per NVDA, versione {0}, è installato e attivo: Kodi parlerà dal prossimo avvio, se NVDA è in esecuzione.", "Installation successful. NVDA support version {0} is installed and enabled: Kodi will speak from its next start, if NVDA is running.")
    AskStart      = @("`n`nVuoi avviare Kodi adesso?", "`n`nDo you want to start Kodi now?")
    StartFailed   = @('Non è stato possibile avviare Kodi. Avvialo dal menu Start.', 'Kodi could not be started. Start it from the Start menu.')
    Removed       = @('Il supporto per NVDA è stato rimosso da Kodi.', 'NVDA support was removed from Kodi.')
    SettingsKept  = @('Le impostazioni sono state conservate.', 'The settings were kept.')
    NotInstalled  = @('Il supporto per NVDA non è installato in Kodi: non c''è nulla da rimuovere.', 'NVDA support is not installed in Kodi: there is nothing to remove.')
    Cancelled     = @('Operazione annullata. Non è stato modificato nulla.', 'Cancelled. Nothing was changed.')
    Failed        = @("L'operazione non è riuscita e Kodi è stato riportato alla situazione precedente.`n`nDettagli: {0}", "The operation failed and Kodi was put back as it was.`n`nDetails: {0}")
    RestoreFailed = @("L'operazione non è riuscita e non è stato possibile ripristinare la copia precedente, che si trova in {1}.`n`nDettagli: {0}", "The operation failed and the previous copy could not be put back. It is in {1}.`n`nDetails: {0}")
    Error         = @("Si è verificato un errore.`n`nDettagli: {0}", "An error occurred.`n`nDetails: {0}")
    Working       = @('Operazione in corso in {0}', 'Working in {0}')
}
function Get-Text([string]$Key) {
    $text = $Texts[$Key][[int]($Language -eq 'en')]
    if ($args.Count) { $text -f $args } else { $text }
}

# --- Messages --------------------------------------------------------------------------------------------------------
# Shows a message and returns the button chosen: OK, Yes, No, Retry or Cancel. Quiet runs return $QuietAnswer.
function Show-Message([string]$Text, [string]$Buttons = 'OK', [string]$Icon = 'Information', [string]$QuietAnswer = 'OK') {
    if (-not $Quiet -or $Buttons -eq 'OK' -or $Icon -eq 'Warning') { Write-Host $Text }
    if ($Quiet) { return $QuietAnswer }
    Add-Type -AssemblyName System.Windows.Forms
    # The invisible topmost owner brings the message in front of the console, so that NVDA reads it at once.
    $owner = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true; ShowInTaskbar = $false }
    try {
        [void]$owner.Handle
        [string][System.Windows.Forms.MessageBox]::Show($owner, $Text, (Get-Text Title), $Buttons, $Icon)
    } finally { $owner.Dispose() }
}

# Ends the script with a message; the main block turns it into the exit code.
class StopInstall : System.Exception {
    [int]$Code
    StopInstall([string]$Message, [int]$Code) : base($Message) { $this.Code = $Code }
}
function Stop-Install([string]$Text, [int]$Code = 1) { throw [StopInstall]::new($Text, $Code) }

# --- Windows and SQLite functions ------------------------------------------------------------------------------------
function Initialize-Native([string]$KodiFolder) {
    if ('NvdaKodi.Native' -as [type]) { return }
    # Windows 10 and later have their own SQLite; Kodi's copy is the fallback.
    $dll = Join-Path ([Environment]::SystemDirectory) 'winsqlite3.dll'
    if (-not (Test-Path -LiteralPath $dll) -and $KodiFolder) { $dll = Join-Path $KodiFolder 'sqlite3.dll' }
    $code = @'
using System;
using System.Runtime.InteropServices;
using System.Text;
namespace NvdaKodi {
    public static class Native {
        [DllImport("kernel32")] static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
        [DllImport("kernel32")] static extern bool CloseHandle(IntPtr handle);
        [DllImport("kernel32", CharSet = CharSet.Unicode)] static extern bool QueryFullProcessImageName(IntPtr process, int flags, StringBuilder name, ref int size);
        // Also works for elevated programs, unlike Process.MainModule. Null when unknown.
        public static string ProcessPath(int pid) {
            IntPtr process = OpenProcess(0x1000, false, pid);
            if (process == IntPtr.Zero) return null;
            try {
                StringBuilder name = new StringBuilder(32768); int size = name.Capacity;
                return QueryFullProcessImageName(process, 0, name, ref size) ? name.ToString() : null;
            } finally { CloseHandle(process); }
        }
    }
    public class Database : IDisposable {
        const string Dll = @"SQLITE_DLL";
        [DllImport(Dll)] static extern int sqlite3_open_v2(byte[] file, out IntPtr db, int flags, IntPtr vfs);
        [DllImport(Dll)] static extern int sqlite3_close(IntPtr db);
        [DllImport(Dll)] static extern int sqlite3_busy_timeout(IntPtr db, int ms);
        [DllImport(Dll)] static extern IntPtr sqlite3_errmsg(IntPtr db);
        [DllImport(Dll)] static extern int sqlite3_prepare_v2(IntPtr db, byte[] sql, int bytes, out IntPtr statement, IntPtr tail);
        [DllImport(Dll)] static extern int sqlite3_step(IntPtr statement);
        [DllImport(Dll)] static extern IntPtr sqlite3_column_text(IntPtr statement, int column);
        [DllImport(Dll)] static extern int sqlite3_finalize(IntPtr statement);
        IntPtr db;
        static byte[] Utf8(string text) { return Encoding.UTF8.GetBytes(text + "\0"); }
        public Database(string file, bool create) {
            int result = sqlite3_open_v2(Utf8(file), out db, create ? 6 : 2, IntPtr.Zero);
            if (result != 0) { string error = Error(); Dispose(); throw new Exception("SQLite: " + error + " (" + file + ")"); }
            sqlite3_busy_timeout(db, 3000);
        }
        string Error() { return db == IntPtr.Zero ? "out of memory" : Marshal.PtrToStringAnsi(sqlite3_errmsg(db)); }
        // Runs one statement and returns the first column of its first row, or null.
        public string Run(string sql) {
            IntPtr statement;
            if (sqlite3_prepare_v2(db, Utf8(sql), -1, out statement, IntPtr.Zero) != 0) throw new Exception("SQLite: " + Error());
            string value = null; int result;
            try {
                result = sqlite3_step(statement);
                if (result == 100) value = Marshal.PtrToStringAnsi(sqlite3_column_text(statement, 0));
                while (result == 100) result = sqlite3_step(statement);
                if (result != 101) throw new Exception("SQLite: " + Error());
            } finally { sqlite3_finalize(statement); }
            return value;
        }
        public void Dispose() { if (db != IntPtr.Zero) sqlite3_close(db); db = IntPtr.Zero; }
    }
}
'@
    Add-Type -TypeDefinition $code.Replace('SQLITE_DLL', $dll)
}

# --- Kodi's add-on database ------------------------------------------------------------------------------------------
$NewDatabase = @'
CREATE TABLE version (idVersion integer, iCompressCount integer)
INSERT INTO version VALUES (33, 0)
CREATE TABLE repo (id integer primary key, addonID text,checksum text, lastcheck text, version text, nextcheck TEXT)
CREATE TABLE addonlinkrepo (idRepo integer, idAddon integer)
CREATE TABLE addons (id INTEGER PRIMARY KEY,metadata BLOB,addonID TEXT NOT NULL,version TEXT NOT NULL,name TEXT NOT NULL,summary TEXT NOT NULL,news TEXT NOT NULL,description TEXT NOT NULL)
CREATE TABLE update_rules (id integer primary key, addonID TEXT, updateRule INTEGER)
CREATE TABLE package (id integer primary key, addonID text, filename text, hash text)
CREATE TABLE installed (id INTEGER PRIMARY KEY, addonID TEXT UNIQUE, enabled BOOLEAN, installDate TEXT, lastUpdated TEXT, lastUsed TEXT, origin TEXT NOT NULL DEFAULT '', disabledReason INTEGER NOT NULL DEFAULT 0)
CREATE INDEX idxAddons ON addons(addonID)
CREATE UNIQUE INDEX ix_addonlinkrepo_1 ON addonlinkrepo ( idAddon, idRepo )
CREATE UNIQUE INDEX ix_addonlinkrepo_2 ON addonlinkrepo ( idRepo, idAddon )
CREATE UNIQUE INDEX idxUpdate_rules ON update_rules(addonID, updateRule)
CREATE UNIQUE INDEX idxPackage ON package(filename)
'@ -split '\r?\n'

# The newest Addons*.db of the main profile, and of every profile that keeps its own databases.
function Get-AddonDatabase([string]$Data) {
    $folders = @(Join-Path $Data 'userdata\Database')
    $profiles = Join-Path $Data 'userdata\profiles'
    if (Test-Path -LiteralPath $profiles) {
        $folders += Get-ChildItem -LiteralPath $profiles -Directory | ForEach-Object { Join-Path $_.FullName 'Database' }
    }
    foreach ($folder in $folders) {
        if (-not (Test-Path -LiteralPath $folder)) { continue }
        Get-ChildItem -LiteralPath $folder -File | Where-Object { $_.Name -match '^Addons\d+\.db$' } |
            Sort-Object { [int]($_.Name -replace '\D') } | Select-Object -Last 1 -ExpandProperty FullName
    }
}

# Enables the add-on in every database, or forgets it with -Remove. Keeps a copy of each database as it was.
function Update-AddonDatabase([string]$Data, [switch]$Remove) {
    $files = @(Get-AddonDatabase $Data)
    $main = Join-Path $Data 'userdata\Database'
    if (-not $Remove -and -not ($files | Where-Object { (Split-Path $_) -eq $main })) {
        [void][IO.Directory]::CreateDirectory($main)
        $new = Join-Path $main 'Addons33.db'
        $db = New-Object NvdaKodi.Database $new, $true
        try {
            [void]$db.Run('BEGIN IMMEDIATE')
            foreach ($sql in $NewDatabase) { [void]$db.Run($sql) }
            [void]$db.Run('COMMIT')
        } catch {
            $db.Dispose()
            Remove-Item -LiteralPath $new -Force
            throw
        } finally { $db.Dispose() }
        $files += $new
    }
    foreach ($file in $files) {
        $db = New-Object NvdaKodi.Database $file, $false
        # Reading first lets SQLite repair what a crash of Kodi may have left behind, so that the copy is sound.
        try { [void]$db.Run('SELECT COUNT(*) FROM installed') } finally { $db.Dispose() }
        Copy-Item -LiteralPath $file -Destination "$file.before-nvda" -Force
        $db = New-Object NvdaKodi.Database $file, $false
        try {
            [void]$db.Run('BEGIN IMMEDIATE')
            if ($Remove) {
                [void]$db.Run("DELETE FROM installed WHERE addonID='$AddonId'")
            } else {
                $now = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss', [Globalization.CultureInfo]::InvariantCulture)
                [void]$db.Run("INSERT OR IGNORE INTO installed (addonID, enabled, installDate) VALUES ('$AddonId', 1, '$now')")
                [void]$db.Run("UPDATE installed SET enabled=1 WHERE addonID='$AddonId'")
                if ($db.Run("SELECT COUNT(*) FROM pragma_table_info('installed') WHERE name='disabledReason'") -eq '1') {
                    [void]$db.Run("UPDATE installed SET disabledReason=0 WHERE addonID='$AddonId'")
                }
            }
            [void]$db.Run('COMMIT')
            $enabled = $db.Run("SELECT enabled FROM installed WHERE addonID='$AddonId'")
            if (($enabled -eq '1') -eq [bool]$Remove) { throw "$file was not updated" }
        } finally { $db.Dispose() } # closing rolls back what was not committed
    }
}

# --- Finding Kodi ----------------------------------------------------------------------------------------------------
# A target is one Kodi: Exe, Data, Version, AppId (Microsoft Store only), Portable.
function New-Target([string]$Exe, [string]$Data, [string]$AppId) {
    $version = $null
    if ($Exe) {
        $info = (Get-Item -LiteralPath $Exe).VersionInfo
        $version = New-Object Version $info.FileMajorPart, $info.FileMinorPart
    }
    [pscustomobject]@{
        Exe = $Exe; Data = $Data; Version = $version; AppId = $AppId
        Portable = [bool]($Exe -and $Data -eq (Join-Path (Split-Path $Exe) 'portable_data'))
    }
}

function Find-ClassicKodi {
    $folders = @(
        foreach ($root in 'HKCU:\Software', 'HKLM:\Software', 'HKLM:\Software\WOW6432Node') {
            $key = Get-Item "$root\Kodi" -ErrorAction SilentlyContinue
            if ($key) { $key.GetValue('') }
            $key = Get-Item "$root\Microsoft\Windows\CurrentVersion\Uninstall\Kodi" -ErrorAction SilentlyContinue
            if ($key) { $key.GetValue('InstallLocation') }
        }
        foreach ($root in $env:ProgramW6432, $env:ProgramFiles, ${env:ProgramFiles(x86)}) { if ($root) { Join-Path $root 'Kodi' } }
    )
    foreach ($folder in $folders) {
        if (-not $folder) { continue }
        $exe = Join-Path $folder.Trim('"') 'kodi.exe'
        if (Test-Path -LiteralPath $exe) { return $exe }
    }
}

function Find-Kodi {
    $classicData = Join-Path $env:APPDATA 'Kodi'
    if ($KodiPath -or $DataPath) {
        $exe = $null
        if ($KodiPath) {
            $exe = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($KodiPath)
            if ($exe -notlike '*.exe') { $exe = Join-Path $exe 'kodi.exe' }
            if (-not (Test-Path -LiteralPath $exe)) { Stop-Install (Get-Text NoKodi) }
        }
        if ($DataPath) {
            $data = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DataPath).TrimEnd('\')
            if (-not $exe) {
                $exe = Join-Path (Split-Path $data) 'kodi.exe'
                if (-not (Test-Path -LiteralPath $exe)) { $exe = Find-ClassicKodi }
            }
        } else {
            $data = Join-Path (Split-Path $exe) 'portable_data'
            if (-not (Test-Path -LiteralPath $data)) { $data = $classicData }
        }
        if ($exe -or $Uninstall) { New-Target $exe $data }
        return
    }
    $exe = Find-ClassicKodi
    # Data left by a Kodi that is gone can still hold the add-on to remove.
    if ($exe -or ($Uninstall -and (Test-Path -LiteralPath $classicData))) { New-Target $exe $classicData }
    foreach ($package in @(Get-AppxPackage -Name 'XBMCFoundation.Kodi' -ErrorAction SilentlyContinue)) {
        $exe = Join-Path $package.InstallLocation 'kodi.exe'
        $data = Join-Path $env:LOCALAPPDATA "Packages\$($package.PackageFamilyName)\LocalCache\Roaming\Kodi"
        New-Target $exe $data "$($package.PackageFamilyName)!Kodi"
    }
}

function Test-Kodi32([string]$Exe) {
    $stream = New-Object IO.FileStream $Exe, 'Open', 'Read', 'ReadWrite'
    try {
        $reader = New-Object IO.BinaryReader $stream
        $stream.Position = 0x3C
        $stream.Position = $reader.ReadInt32() + 4
        $reader.ReadUInt16() -eq 0x14C
    } finally { $stream.Dispose() }
}

# A kodi.exe whose path cannot be read counts as running: better to ask once too often.
function Test-KodiRunning([string]$Exe) {
    foreach ($process in @(Get-Process -Name kodi -ErrorAction SilentlyContinue)) {
        $path = [NvdaKodi.Native]::ProcessPath($process.Id)
        if (-not $path -and $process.HasExited) { continue }
        if (-not $path -or -not $Exe -or $path -eq $Exe) { return $true }
    }
    $false
}

function Wait-KodiClosed($Targets) {
    while ($Targets | Where-Object { Test-KodiRunning $_.Exe }) {
        if ($Quiet) { Stop-Install (Get-Text RunningQuiet) 3 }
        if ((Show-Message (Get-Text Running) 'RetryCancel' 'Warning') -ne 'Retry') { Stop-Install (Get-Text Cancelled) 2 }
        Start-Sleep -Seconds 2 # Kodi needs a moment to save its data after its window closes
    }
}

function Test-Nvda {
    foreach ($key in 'HKLM:\SOFTWARE\NVDA', 'HKLM:\SOFTWARE\WOW6432Node\NVDA',
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\NVDA', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\NVDA') {
        if (Test-Path $key) { return $true }
    }
    [bool](Get-Process -Name nvda -ErrorAction SilentlyContinue) # portable copy
}

# --- Files -----------------------------------------------------------------------------------------------------------
function Get-AddonVersion([string]$Folder) {
    try {
        $xml = New-Object Xml.XmlDocument
        $xml.Load((Join-Path $Folder 'addon.xml'))
        if ($xml.addon.id -eq $AddonId) { $xml.addon.version }
    } catch { Write-Verbose "$_" }
}

function Find-Source {
    foreach ($parent in $PSScriptRoot, (Split-Path $PSScriptRoot)) {
        $folder = Join-Path $parent $AddonId
        if ((Get-AddonVersion $folder) -and (Test-Path -LiteralPath "$folder\service.py") -and
            (Test-Path -LiteralPath "$folder\resources\bin\x64\nvdaControllerClient.dll")) { return $folder }
    }
    Stop-Install (Get-Text NoSource $AddonId)
}

function Copy-Addon([string]$From, [string]$To) {
    [void][IO.Directory]::CreateDirectory($To)
    foreach ($item in Get-ChildItem -LiteralPath $From -Force) {
        if ($item.Name -eq '__pycache__' -or $item.Extension -eq '.pyc') { continue }
        $target = Join-Path $To $item.Name
        if ($item.PSIsContainer) { Copy-Addon $item.FullName $target; continue }
        Copy-Item -LiteralPath $item.FullName -Destination $target
        if ((Get-Item -LiteralPath $target -Force).Length -ne $item.Length) { throw "$target is incomplete" }
    }
}

# Antivirus programs may hold a folder for a moment.
function Move-Folder([string]$From, [string]$To) {
    for ($try = 1; ; $try++) {
        try { [IO.Directory]::Move($From, $To); return }
        catch { if ($try -ge 5) { throw } else { Start-Sleep -Milliseconds 500 } }
    }
}

function Remove-Folder([string]$Folder) {
    if (Test-Path -LiteralPath $Folder) { Remove-Item -LiteralPath $Folder -Recurse -Force }
}

# Takes the installed copy out of the add-ons folder, puts the new one in and updates the database. If anything
# fails the old copy goes back. The work folder is outside "addons", where Kodi would see it, but on the same disk.
function Set-Addon([string]$Data, [string]$Source) {
    $addon = Join-Path $Data "addons\$AddonId"
    $work = Join-Path $Data "$AddonId.installer"
    $old = Join-Path $work 'old'
    $new = Join-Path $work 'new'
    if ((Test-Path -LiteralPath $old) -and -not (Test-Path -LiteralPath $addon)) { Move-Folder $old $addon } # interrupted run
    Remove-Folder $work
    try {
        [void][IO.Directory]::CreateDirectory($work)
        [void][IO.Directory]::CreateDirectory((Split-Path $addon))
        if ($Source) { Copy-Addon $Source $new }
        if (Test-Path -LiteralPath $addon) { Move-Folder $addon $old }
        if ($Source) { Move-Folder $new $addon }
        Update-AddonDatabase $Data -Remove:(-not $Source)
        if ($Source -and (Get-AddonVersion $addon) -ne (Get-AddonVersion $Source)) { throw "$addon is not valid" }
    } catch {
        $problem = $_.Exception.GetBaseException().Message
        try {
            if (Test-Path -LiteralPath $old) {
                Remove-Folder $addon
                Move-Folder $old $addon
            } elseif ($Source -and -not (Test-Path -LiteralPath $new)) { Remove-Folder $addon } # it was a first installation
            Remove-Folder $work
        } catch { Stop-Install (Get-Text RestoreFailed $problem $old) }
        Stop-Install (Get-Text Failed $problem)
    }
    try { Remove-Folder $work } catch { Write-Host "$_" } # harmless leftovers, removed by the next run
}

# --- Main ------------------------------------------------------------------------------------------------------------
function Install-Addon($Targets) {
    $source = Find-Source
    $version = Get-AddonVersion $source
    if (-not (Test-Nvda) -and (Show-Message (Get-Text NoNvda) 'YesNo' 'Warning' 'Yes') -ne 'Yes') { Stop-Install (Get-Text Cancelled) 2 }
    $current = $Targets | ForEach-Object { Get-AddonVersion (Join-Path $_.Data "addons\$AddonId") } | Select-Object -First 1
    $question = if ($current) { Get-Text ConfirmUpdate $version $current } else { Get-Text ConfirmNew $version }
    if ((Show-Message $question 'YesNo' 'Question' 'Yes') -ne 'Yes') { Stop-Install (Get-Text Cancelled) 2 }
    Wait-KodiClosed $Targets
    foreach ($target in $Targets) {
        Write-Host (Get-Text Working $target.Data)
        Set-Addon $target.Data $source
    }
    $done = Get-Text Installed $version
    if ($Quiet) { Write-Host $done; return }
    if ((Show-Message ($done + (Get-Text AskStart)) 'YesNo') -ne 'Yes') { return }
    $target = $Targets[0]
    try {
        if ($target.AppId) { Start-Process explorer.exe "shell:AppsFolder\$($target.AppId)" }
        elseif ($target.Portable) { Start-Process $target.Exe '-p' -WorkingDirectory (Split-Path $target.Exe) }
        else { Start-Process $target.Exe -WorkingDirectory (Split-Path $target.Exe) }
    } catch { [void](Show-Message (Get-Text StartFailed) 'OK' 'Warning') }
}

function Uninstall-Addon($Targets) {
    $Targets = @($Targets | Where-Object {
        (Test-Path -LiteralPath (Join-Path $_.Data "addons\$AddonId")) -or
        (Test-Path -LiteralPath (Join-Path $_.Data "userdata\keymaps\$AddonId.xml")) })
    if (-not $Targets) { [void](Show-Message (Get-Text NotInstalled)); return }
    if ((Show-Message (Get-Text ConfirmRemove) 'YesNo' 'Question' 'Yes') -ne 'Yes') { Stop-Install (Get-Text Cancelled) 2 }
    Wait-KodiClosed $Targets
    $settings = @()
    foreach ($target in $Targets) {
        Write-Host (Get-Text Working $target.Data)
        Set-Addon $target.Data
        foreach ($folder in @(Join-Path $target.Data 'userdata') + @(Get-ChildItem -Path (Join-Path ([WildcardPattern]::Escape($target.Data)) 'userdata\profiles\*') -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })) {
            $keymap = Join-Path $folder "keymaps\$AddonId.xml"
            if (Test-Path -LiteralPath $keymap) { Remove-Item -LiteralPath $keymap -Force }
            $data = Join-Path $folder "addon_data\$AddonId"
            if (Test-Path -LiteralPath $data) { $settings += $data }
        }
    }
    $done = Get-Text Removed
    if ($settings) {
        if ((Show-Message (Get-Text AskSettings) 'YesNo' 'Question' 'No') -eq 'Yes') { $settings | ForEach-Object { Remove-Folder $_ } }
        else { $done += ' ' + (Get-Text SettingsKept) }
    }
    [void](Show-Message $done)
}

try {
    if (-not [Environment]::Is64BitOperatingSystem) { Stop-Install (Get-Text NotX64) }
    $targets = @(Find-Kodi)
    if (-not $targets) { Stop-Install (Get-Text NoKodi) }
    if (-not $Uninstall) {
        # With two Kodis, one that is too old does not prevent installing into the other.
        $good = @($targets | Where-Object { $_.Version.Major -ge $MinimumKodi -and -not (Test-Kodi32 $_.Exe) })
        if (-not $good) {
            if ($targets[0].Version.Major -lt $MinimumKodi) { Stop-Install (Get-Text OldKodi $targets[0].Version) }
            Stop-Install (Get-Text Kodi32)
        }
        $targets = $good
    }
    $exe = $targets[0].Exe
    Initialize-Native $(if ($exe) { Split-Path $exe })
    if ($Uninstall) { Uninstall-Addon $targets } else { Install-Addon $targets }
    exit 0
} catch {
    $problem = $_.Exception
    if ($problem -is [StopInstall]) {
        $icon = if ($problem.Code -eq 2) { 'Information' } else { 'Error' }
        [void](Show-Message $problem.Message 'OK' $icon)
        exit $problem.Code
    }
    [void](Show-Message (Get-Text Error "$($problem.GetBaseException().Message) ($($_.InvocationInfo.ScriptLineNumber))") 'OK' 'Error')
    exit 1
}
