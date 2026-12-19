param([switch]$Setup,[switch]$Test,[switch]$Remove)
$ErrorActionPreference="Stop"
$homeLink=Join-Path ([Environment]::GetFolderPath('Desktop')) 'AN5W3R 相册管理.lnk'
$boot=Join-Path ([Environment]::GetFolderPath('Startup')) 'AN5Share.lnk'
$ws=New-Object -ComObject WScript.Shell
if($Setup){
 $shortcut=$ws.CreateShortcut($homeLink)
 $shortcut.TargetPath="$PSHOME\powershell.exe"
 $shortcut.Arguments="-NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File ""$PSCommandPath"""
 $shortcut.Save()
 $shortcut=$ws.CreateShortcut($boot)
 $shortcut.TargetPath="$env:SystemRoot\System32\wsl.exe"
 $shortcut.Arguments="-d Ubuntu-22.04 --exec /bin/sleep infinity"
 $shortcut.WindowStyle=7
 $shortcut.Save()
 return
}
if($Remove){
 foreach($item in @($boot,$homeLink)){if(Test-Path $item){Remove-Item -LiteralPath $item}}
 return
}
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
function Invoke-Gallery($action,$payload){
 $out=wsl.exe -d Ubuntu-22.04 -u root -- python3 /opt/an5w3r-share/manage.py $action $payload
 if($LASTEXITCODE -ne 0){throw '操作失败，请检查 Ubuntu 服务'}
 return $out
}
$form=New-Object Windows.Forms.Form
$form.Text='拾光 · AN5W3R 相册管理'
$form.ClientSize=New-Object Drawing.Size(935,625)
$form.AutoScroll=$true
$form.Font=New-Object Drawing.Font('Microsoft YaHei UI',10)
$form.StartPosition='CenterScreen'
function Add-Widget($type,$caption,$left,$top,$width,$height){
 $widget=New-Object "Windows.Forms.$type"
 $widget.Text=$caption
 $widget.SetBounds($left,$top,$width,$height)
 $form.Controls.Add($widget)
 return $widget
}
$status=Add-Widget Label '' 18 16 540 30
$list=Add-Widget ListBox '' 18 50 532 150
function Update-View {
 $data=Invoke-Gallery status
 $list.Items.Clear()
 $names=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($data[0])) | ConvertFrom-Json
 foreach($name in $names){[void]$list.Items.Add($name)}
 $status.Text="Apache $($data[1])      相册 $($data[2])      Dufs "+$(if($data -contains 'dufs'){'运行中'}else{'未就绪'})
}
function Invoke-Button($action){
 if($action -in @('添加目录','更换目录','移除目录')){
  $index=$list.SelectedIndex
  if($index -lt 0 -and $action -ne '添加目录'){throw '请先选择目录'}
  if($action -eq '移除目录'){$list.Items.RemoveAt($index)}
  else{
   $picker=New-Object Windows.Forms.FolderBrowserDialog
   if($picker.ShowDialog() -ne 'OK'){return}
   $selected=$picker.SelectedPath
   if($selected -notmatch '^[a-z]:\\.' -or $list.Items.Contains($selected)){throw '请选择未添加的本地子目录'}
   if($action -eq '添加目录'){[void]$list.Items.Add($selected)}else{$list.Items[$index]=$selected}
  }
  $json=ConvertTo-Json -InputObject @($list.Items) -Compress
  Invoke-Gallery save ([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
 }elseif($action -eq '二维码'){Start-Process "$PSScriptRoot\qr.png";return}
 elseif($action -eq '打开网页'){Start-Process 'http://192.168.137.1:8080/share';return}
 elseif($action -eq '卸载'){
  if([Windows.Forms.MessageBox]::Show('卸载服务并删除索引缓存？保留全部照片。','卸载','YesNo') -eq 'Yes'){
   wsl.exe -d Ubuntu-22.04 -u root -- bash /opt/an5w3r-share/uninstall.sh
   if($LASTEXITCODE -ne 0){throw '卸载失败'}
   & $PSCommandPath -Remove
   $form.Close()
  }
  return
 }else{
  Invoke-Gallery (@{'启动'='start';'停止'='stop';'刷新索引'='restart';'清理缓存'='clear'}[$action])
 }
 Start-Sleep -Milliseconds 1400
 Update-View
 Update-Accounts
}
$number=0
foreach($label in @('添加目录','更换目录','移除目录','启动','停止','刷新索引','清理缓存','二维码','打开网页','卸载')){
 $button=Add-Widget Button $label (18+107*($number%5)) (202+46*[Math]::Floor($number/5)) 104 40
 $button.Add_Click({try{Invoke-Button $this.Text}catch{[Windows.Forms.MessageBox]::Show($_.Exception.Message);Update-View}})
 $number++
}
$note=Add-Widget Label "http://192.168.137.1:8080/share  ·  热点访客免登录，只读。$([Environment]::NewLine)仅选择允许所有访客查看的文件夹。更换目录会重启共享服务。$([Environment]::NewLine)快捷方式的目标必须位于已添加的目录内。" 18 310 530 90
$heading=Add-Widget Label '公网用户管理  ·  保存后需重新登录，热点访问不受影响' 18 398 540 30
$null=Add-Widget Label '所选用户的共享目录权限' 575 16 340 30
$panel=Add-Widget Panel '' 575 50 345 470
$panel.AutoScroll=$true
$null=Add-Widget Label '仅预览仅提供图片预览，不能获取原件。设置完成后点击左侧「保存用户」。' 575 530 330 85
function Show-Permissions {
 $panel.Controls.Clear()
 $top=0
 foreach($folder in $list.Items){
  $caption=New-Object Windows.Forms.Label
  $caption.Text=$folder
  $caption.AutoEllipsis=$true
  $caption.SetBounds(0,$top,307,24)
  $box=New-Object Windows.Forms.ComboBox
  $box.DropDownStyle='DropDownList'
  $box.Items.AddRange([object[]]@('隐藏','仅预览图片','预览和下载'))
  $box.Tag=$folder
  $box.SetBounds(0,($top+26),300,32)
  $box.SelectedIndex=0
  if($accounts.SelectedIndex -gt 0){
   $rules=$script:records[$accounts.SelectedIndex-1].grants
   if($null -eq $rules){$box.SelectedIndex=2}else{$box.SelectedIndex=[int]$rules.$folder}
  }
  $panel.Controls.AddRange([Windows.Forms.Control[]]@($caption,$box))
  $top+=75
 }
}
$accounts=Add-Widget ComboBox '' 18 430 235 30
$accounts.DropDownStyle='DropDownList'
$null=Add-Widget Label '用户名' 18 472 90 28
$username=Add-Widget TextBox '' 110 468 195 30
$null=Add-Widget Label '新密码' 18 510 90 28
$secret=Add-Widget TextBox '' 110 506 195 30
$null=Add-Widget Label '确认密码' 18 548 90 28
$confirmSecret=Add-Widget TextBox '' 110 544 195 30
$secret.UseSystemPasswordChar=$true
$confirmSecret.UseSystemPasswordChar=$true
$null=Add-Widget Label '密码 6–128 位。仅改用户名时密码留空。公网 HTTP 请用独立密码。' 18 586 540 32
$saveUser=Add-Widget Button '保存用户' 330 466 110 40
$removeUser=Add-Widget Button '删除用户' 330 520 110 40
$accounts.Add_SelectedIndexChanged({
 $username.Text=if($accounts.SelectedIndex -gt 0){[string]$accounts.SelectedItem}else{''}
 $secret.Clear()
 $confirmSecret.Clear()
 Show-Permissions
 $removeUser.Enabled=$accounts.SelectedIndex -gt 0 -and $accounts.Items.Count -gt 2
})
function Update-Accounts {
 $encoded=wsl.exe -d Ubuntu-22.04 -u root -- python3 /opt/an5-relay/accounts.py list
 if($LASTEXITCODE -ne 0){throw '用户列表读取失败'}
 $entries=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encoded)) | ConvertFrom-Json
 $accounts.Items.Clear()
 [void]$accounts.Items.Add('＋ 新增用户')
 $script:records=@($entries)
 foreach($entry in $entries){[void]$accounts.Items.Add($entry.name)}
 $accounts.SelectedIndex=1
}
function Save-Account($operation){
 $old=[string]$accounts.SelectedItem
 $name=$username.Text.Trim()
 if($operation -eq 'delete'){
  if([Windows.Forms.MessageBox]::Show("确认删除公网用户 $old ？",'删除用户','YesNo') -ne 'Yes'){return}
 }else{
  if($accounts.SelectedIndex -eq 0){$operation='add';$old=''}
  if($name -notmatch '^[\w.-]{1,40}$'){throw '用户名限 1–40 个中文、字母、数字、点、横线或下划线'}
  if($name -cne $old -and $accounts.Items.Contains($name)){throw '用户名已存在'}
  if($secret.Text -cne $confirmSecret.Text){throw '两次输入的密码不一致'}
  if($operation -eq 'add' -or $secret.Text.Length){
   if($secret.Text.Trim().Length -eq 0 -or $secret.Text.Length -lt 6 -or $secret.Text.Length -gt 128){throw '请使用 6–128 位密码'}
  }
 }
 $grants=@{}
 foreach($widget in $panel.Controls){
  if($widget -is [Windows.Forms.ComboBox]){$grants[$widget.Tag]=$widget.SelectedIndex}
 }
 $request=@{old=$old;name=$name;password=$secret.Text;grants=$grants} | ConvertTo-Json -Compress
 $encoded=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($request))
 $encoded | wsl.exe -d Ubuntu-22.04 -u root -- python3 /opt/an5-relay/accounts.py $operation
 if($LASTEXITCODE -ne 0){throw '操作失败，请重新打开管理器并检查账号和服务状态'}
 Update-Accounts
 if($operation -ne 'delete'){$accounts.SelectedItem=$name}
 [void][Windows.Forms.MessageBox]::Show('已更新。公网用户需重新登录。')
}
$saveUser.Add_Click({try{Save-Account edit}catch{[void][Windows.Forms.MessageBox]::Show($_.Exception.Message)}})
$removeUser.Add_Click({try{Save-Account delete}catch{[void][Windows.Forms.MessageBox]::Show($_.Exception.Message)}})
Update-View
try{Update-Accounts}catch{$heading.Text='公网账号服务不可用';$saveUser.Enabled=$false;$removeUser.Enabled=$false;if($Test){throw}}
if($Test){$status.Text;$list.Items;return}
[void]$form.ShowDialog()
