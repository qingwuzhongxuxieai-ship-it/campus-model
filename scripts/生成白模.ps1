[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Project,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [string]$Blender=$env:BLENDER_EXE
)
$ErrorActionPreference='Stop'
$source=(Resolve-Path -LiteralPath $Project).ProviderPath
$target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
if(Test-Path -LiteralPath $target){throw "输出目录已存在，请改用新版本目录：$target"}
if(-not $Blender){
    $found=Get-Command blender.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if($found){$Blender=$found.Source}
}
if(-not $Blender -and $env:ProgramFiles){
    $auto=Get-ChildItem -Path "$env:ProgramFiles\Blender Foundation\Blender *\blender.exe" -File -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1
    if($auto){$Blender=$auto.FullName}
}
if(-not $Blender -or -not (Test-Path -LiteralPath $Blender -PathType Leaf)){throw '请用 -Blender 指定 blender.exe 的完整路径。'}
$runtime=(Resolve-Path -LiteralPath $Blender).ProviderPath
$script=Join-Path $PSScriptRoot 'campus.py'
& $runtime -b --factory-startup --python-exit-code 1 -P $script -- $source $target
if($LASTEXITCODE -ne 0){throw "Blender 执行失败，退出码 $LASTEXITCODE；请核对上方报错。"}
foreach($f in '体量白模.blend','体量白模.glb','编号总图.svg','回读检查.txt'){
    if(-not (Test-Path -LiteralPath (Join-Path $target $f) -PathType Leaf)){throw "未生成 $f"}
}
Write-Output "已输出并回读：$target"
