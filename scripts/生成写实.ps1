[CmdletBinding(DefaultParameterSetName='Build')]
param(
    [Parameter(Mandatory=$true,ParameterSetName='Build')][string]$Project,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [Parameter(ParameterSetName='Build')][string]$BaseModel,
    [Parameter(Mandatory=$true,ParameterSetName='Preserve')][string]$Preserve,
    [Parameter(ParameterSetName='Build')][ValidateSet('auto','portable','local')][string]$Library='auto',
    [ValidateRange(0,2)][double]$Age,
    [Parameter(ParameterSetName='Build')][ValidateSet(1024,2048,4096,8192)][int]$Atlas,
    [Parameter(ParameterSetName='Build')][ValidateRange(0,2147483647)][int]$Seed,
    [Parameter(ParameterSetName='Build')][switch]$PlainGeometry,
    [Parameter(ParameterSetName='Build')][switch]$NoViewer,
    [string]$Blender=$env:BLENDER_EXE
)
$ErrorActionPreference='Stop'
$target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
if(Test-Path -LiteralPath $target){throw "输出目录已存在，请指定新版本：$target"}
if(-not $Blender){
    $command=Get-Command blender.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if($command){$Blender=$command.Source}
}
if(-not $Blender -and $env:ProgramFiles){
    $auto=Get-ChildItem -Path "$env:ProgramFiles\Blender Foundation\Blender *\blender.exe" -File -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1
    if($auto){$Blender=$auto.FullName}
}
if(-not $Blender){
    $settings=Join-Path $PSScriptRoot 'blender.local.txt'
    if(Test-Path -LiteralPath $settings -PathType Leaf){$Blender=(Get-Content -LiteralPath $settings -Encoding UTF8 -TotalCount 1).Trim()}
}
if(-not $Blender -or -not (Test-Path -LiteralPath $Blender -PathType Leaf)){throw '请通过 -Blender 或 BLENDER_EXE 指明 blender.exe。'}
$runtime=(Resolve-Path -LiteralPath $Blender).ProviderPath
if($PSCmdlet.ParameterSetName -eq 'Preserve'){
    $script=Join-Path $PSScriptRoot 'preserve_look.py'
    $params=@((Resolve-Path -LiteralPath $Preserve).ProviderPath,$target)
    $expected=@('原场景-保真重建.blend','保真核验.json')
}else{
    $script=Join-Path $PSScriptRoot 'patina.py'
    $source=(Resolve-Path -LiteralPath $Project).ProviderPath
    $params=@($source,$target,'--library',$Library)
    if($BaseModel){$params+=@('--base',(Resolve-Path -LiteralPath $BaseModel).ProviderPath)}
    if($PSBoundParameters.ContainsKey('Seed')){$params+=@('--seed',[string]$Seed)}
    if($PSBoundParameters.ContainsKey('Atlas')){$params+=@('--atlas',[string]$Atlas)}
    if($PlainGeometry){$params+='--plain-geometry'}
    if($NoViewer){$params+='--no-viewer'}
    $expected=@('校园写实.blend','校园写实.glb','编号总图.svg','回读检查.txt','材质核验.json')
    if(-not $NoViewer){$expected+='校园漫游.html'}
}
if($PSBoundParameters.ContainsKey('Age')){$params+=@('--age',$Age.ToString([Globalization.CultureInfo]::InvariantCulture))}
& $runtime -b --factory-startup --disable-autoexec --python-exit-code 1 -P $script -- @params
if($LASTEXITCODE -ne 0){throw "Blender 退出码 $LASTEXITCODE，请查看前面的诊断信息。"}
foreach($item in $expected){
    $file=Get-Item -LiteralPath (Join-Path $target $item)
    if($file.Length -lt 10){throw "未生成 $item"}
}
Write-Output "已生成并回读：$target"
