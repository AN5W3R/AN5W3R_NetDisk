param([string]$StateDir="$HOME\.an5-netdisk",[string]$Server,[switch]$Setup)
$ErrorActionPreference='Stop'
if($Setup){
 $shell=New-Object -ComObject WScript.Shell
 $shortcut=$shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'AN5W3R NetDisk 2.lnk'))
 $shortcut.TargetPath="$PSHOME\powershell.exe"
 $shortcut.Arguments="-NoProfile -STA -WindowStyle Hidden -File ""$PSCommandPath"" -StateDir ""$StateDir"" -Server ""$Server"""
 $shortcut.Save()
 return
}
if(!$Server){
 $config=Get-Content -Raw -Encoding UTF8 "$StateDir\settings.json" | ConvertFrom-Json
 $Server="http://$($config.host):$($config.port)"
}
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$form=New-Object Windows.Forms.Form
$form.Text='AN5W3R NetDisk 2'
$form.ClientSize=New-Object Drawing.Size(460,370)
function Invoke-Console($payload){
 $bytes=[Text.Encoding]::UTF8.GetBytes(($payload|ConvertTo-Json -Compress))
 Invoke-RestMethod -Method Post -Uri "$Server/admin/api" -ContentType 'application/json' -Headers @{'X-Album-Admin'='1'} -Body $bytes
}
$list=New-Object Windows.Forms.ListBox
$list.SetBounds(15,15,430,210)
$form.Controls.Add($list)
function Update-Shares {
 $script:status=Invoke-Console @{action='status'}
 $list.Items.Clear()
 foreach($folder in $status.folders){[void]$list.Items.Add($folder)}
}
$index=0
foreach($title in @('添加目录','更换目录','移除目录','刷新索引','清理缓存','用户与权限','打开相册','二维码','刷新')){
 $button=New-Object Windows.Forms.Button
 $button.SetBounds((15+145*($index%3)),(230+43*[math]::Floor($index/3)),136,38)
 $button.Text=$title
 $button.Add_Click({
  try{
   $title=$this.Text
   if($title -eq '打开相册'){Start-Process "$Server/share";return}
   if($title -eq '二维码'){Start-Process "$StateDir\qr.png";return}
   if($title -eq '用户与权限'){Start-Process "$Server/admin";return}
   $action=@{'添加目录'='append';'更换目录'='replace';'移除目录'='remove';'刷新索引'='restart';'清理缓存'='clear'}[$title]
   if($action){
    $payload=@{action=$action;folders=@($status.folders);previous=$list.SelectedItem}
    if($action -in 'replace','remove' -and $list.SelectedIndex -lt 0){throw '请先选择目录'}
    if($action -in 'replace','append'){
     $picker=New-Object Windows.Forms.FolderBrowserDialog
     if($picker.ShowDialog() -ne 'OK'){return}
     $payload.folder=$picker.SelectedPath
    }
    [void](Invoke-Console $payload)
   }
   Update-Shares
  }catch{
   $message=$_.Exception.Message
   if($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 403){
    $message='网盘服务账号无权访问目录。请检查目标目录的读取权限及各级父目录的穿行权限。'
   }
   [void][Windows.Forms.MessageBox]::Show($message)
  }
 })
 $form.Controls.Add($button)
 $index++
}
Update-Shares
[void]$form.ShowDialog()
