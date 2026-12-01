param([string] $Raw = (Join-Path $PSScriptRoot 'wsa_gate_raw'))
$ErrorActionPreference='Stop'
function Norm($vec) { [Math]::Sqrt(($vec | ForEach-Object {$_*$_} | Measure-Object -Sum).Sum) }
function Delta($a,$b) { 0..($a.Count-1) | ForEach-Object {$a[$_]-$b[$_]} }
function Angle($a,$b) { $dot=0.0; for($i=0;$i -lt 4;$i++){$dot+=$a[$i]*$b[$i]}; 360/[Math]::PI*[Math]::Acos([Math]::Min(1.0,[Math]::Abs($dot))) }
function Label($r){ if($r.ok){'OK'}else{"$($r.stage)/$($r.reason)"} }
function Load([string]$stem){ Get-Content -LiteralPath (Join-Path $Raw "bench_r7_$stem.jsonl") | ForEach-Object {$_|ConvertFrom-Json} }
foreach($c in 0,3) {
    $base='trace_baseline_'+$c; $tune='trace_continuous_'+$c
    $done=@($base,$tune | Where-Object {Test-Path -LiteralPath (Join-Path $Raw "bench_r7_${_}_summary.json")})
    if($done.Count -ne 2){"주변${c}: 쌍 미완료"; continue}
    $index=@{}; $oldBase=@{}; $oldTune=@{}
    Load "base_$c" | ForEach-Object {$oldBase[$_.seed]=$_}
    Load "continuous_$c" | ForEach-Object {$oldTune[$_.seed]=$_}
    Load $base | ForEach-Object {$index[$_.seed]=$_}
    $rows=@(Load $tune | Sort-Object seed)
    if($rows.Count -ne $index.Count){throw 'Trace pair count mismatch'}
    "### 주변 $c ($($rows.Count)쌍)"
    '|seed|part/dest|기준선→연속 상승|상대 이동 mm / 회전 °|상대 각속도 전→후 rad/s|후보 충돌 위치|'
    '|---:|---|---|---|---|---|'
    foreach($row in $rows) {
        $old=$index[$row.seed]
        if(!$old -or $old.stage -eq 'error' -or $row.stage -eq 'error' -or (Label $old) -ne (Label $oldBase[$row.seed]) -or (Label $row) -ne (Label $oldTune[$row.seed])){throw "Outcome did not replay $($row.seed): $(Label $old) → $(Label $row)"}
        $l=$old.skills.grasp_lift.events.r7_lift_end; $r=$row.skills.grasp_lift.events.r7_lift_end
        $pose='-'; $omega='-'
        if($l -and $r){$pose='{0:F1} / {1:F1}' -f (1000*(Norm (Delta $l.object_in_grip_m $r.object_in_grip_m))), (Angle $l.object_in_grip_quat_wxyz $r.object_in_grip_quat_wxyz); $omega='{0:F2} → {1:F2}' -f (Norm $l.relative_omega_grip_rad_s),(Norm $r.relative_omega_grip_rad_s)}
        $pen=@($row.skills.place.events.r7_place_steps | Where-Object penetration | ForEach-Object {"$($_.phase):$($_.penetration.robot_body)/$($_.penetration.fixture)"}) -join '; '
        if($row.ok -ne $old.ok -or $pen){"|$($row.seed)|$($row.part_id)/$($row.dest)|$(Label $old) → $(Label $row)|$pose|$omega|$pen|"}
    }
    ''
    foreach($variant in 'baseline','continuous') {
        $group=if($variant -eq 'baseline'){$index.Values}else{$rows}
        foreach($part in 'P04','P06'){
            $g=@($group | Where-Object {$_.part_id -eq $part -and $_.dest -eq 'put_aside' -and $_.skills.place.events.r7_release_before})
            foreach($row in $g | Sort-Object seed){
                $e=$row.skills.place.events; $b=$e.r7_release_before; $o=$e.r7_release_open; $q=$e.r7_release_retreat
                $up='{0:F2}→{1:F2}→{2:F2}' -f [Math]::Abs($b.object_up_T[2]),[Math]::Abs($o.object_up_T[2]),[Math]::Abs($q.object_up_T[2]); $delta='{0:F1}' -f (1000*(Norm (Delta $o.xyz_T[0..1] $b.xyz_T[0..1])))
                "- $variant $part $($row.seed): $(Label $row); |up.z| $up, XY 개방 변위 $delta mm, 사전 접촉 $($b.object_fixture_contacts -join ',')."
            }
        }
    }
    ''
}
