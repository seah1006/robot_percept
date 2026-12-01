param([string] $Raw = (Join-Path $PSScriptRoot 'wsa_gate_raw'), [string] $QualifiedVariant)
$ErrorActionPreference='Stop'
function Load-Group([string] $tag, [int] $clutter, [bool] $historical=$false) {
    if ($historical) { $stem = 'bench_r5_final' }
    else { $stem = "bench_r7_${tag}_${clutter}" }
    $summary = Join-Path $Raw "${stem}_summary.json"
    if (!(Test-Path -LiteralPath $summary)) { return }
    Get-Content -LiteralPath (Join-Path $Raw "${stem}.jsonl") |
        ForEach-Object { $_ | ConvertFrom-Json } | Where-Object clutter -eq $clutter
}
function Compare-Group($before, $after, $clutter) {
    if ($before.Count -ne 192 -or $after.Count -ne 192) { throw "Expected 192 rows per side: clutter $clutter" }
    $bySeed=@{}
    foreach ($row in $before) { if ($bySeed.ContainsKey($row.seed)) { throw 'Duplicate seed' }; $bySeed[$row.seed]=$row }
    $wins=0; $loss=0; $changes=0
    foreach ($row in $after) {
        if ($row.excluded -or $row.stage -eq 'error') { throw "Invalid bench row $($row.seed)" }
        $old=$bySeed[$row.seed]
        if (!$old -or $old.arm -ne $row.arm -or ($old.spec | ConvertTo-Json -Depth 20 -Compress) -cne ($row.spec | ConvertTo-Json -Depth 20 -Compress)) { throw "Paired scene mismatch $($row.seed)" }
        $bySeed.Remove($row.seed)
        if ($row.ok -and !$old.ok) { $wins++ }
        if (!$row.ok -and $old.ok) { $loss++ }
        if ($old.stage -ne $row.stage -or $old.reason -ne $row.reason) { $changes++ }
    }
    "- 주변 ${clutter}: 동일 seed/장면/팔 $($after.Count)/192, 실패→성공 $wins, 성공→실패 $loss, stage 또는 reason 변경 $changes."
    '|부품|기준선|후보|순증|'
    '|---|---:|---:|---:|'
    foreach ($part in @('P01','P02','P03','P04','P05','P06','합계')) {
        $b = @($before | Where-Object { $part -eq '합계' -or $_.part_id -eq $part })
        $a = @($after | Where-Object { $part -eq '합계' -or $_.part_id -eq $part })
        $bo = @($b | Where-Object ok).Count; $ao = @($a | Where-Object ok).Count
        "|$part|$bo/$($b.Count)|$ao/$($a.Count)|$($ao-$bo)|"
    }
    $selector = { if ($_.stage -eq 'judge') { 'judge' } else { "$($_.stage)/$($_.reason)" } }
    $bFaults = @($before | Where-Object { !$_.ok } | Group-Object -Property $selector -AsHashTable -AsString)
    $aFaults = @($after | Where-Object { !$_.ok } | Group-Object -Property $selector -AsHashTable -AsString)
    '|실패 단계/코드|기준선|후보|'
    '|---|---:|---:|'
    @($bFaults[0].Keys; $aFaults[0].Keys) | Sort-Object -Unique | ForEach-Object { "|$_|$($bFaults[0][$_].Count)|$($aFaults[0][$_].Count)|" }
    foreach ($phase in 'closure','lift','post_lift') {
        $p = { $_.stage -eq 'grasp_lift' -and $_.reason -eq 'GRASP_SLIP' -and $_.skills.grasp_lift.events.stage -eq $phase }
        "|grasp_lift/GRASP_SLIP ($phase)|$(@($before | Where-Object $p).Count)|$(@($after | Where-Object $p).Count)|"
    }
    ''
    foreach ($part in 'P04','P06') {
        $judgeSpec={ $_.part_id -eq $part -and $_.dest -eq 'put_aside' -and $_.judge }
        $bj=@($before | Where-Object $judgeSpec); $aj=@($after | Where-Object $judgeSpec)
        $check={ !$_.judge.upright -or !$_.judge.footprint_inside }
        "- ${part} put_aside, 판정 도달 중 upright 또는 footprint 실패: $(@($bj | Where-Object $check).Count)/$($bj.Count) → $(@($aj | Where-Object $check).Count)/$($aj.Count) (도달 집합은 같지 않을 수 있음)."
    }
    ''
}
$pairs = @(@('historical','base'), @('base','continuous'))
if ($QualifiedVariant) { $pairs += ,@('base',$QualifiedVariant); $pairs += ,@('holdout_base',"holdout_$QualifiedVariant") }
foreach ($pair in $pairs) {
    "### $($pair[0]) → $($pair[1])"
    foreach ($clutter in 0,3) {
        $before=@(Load-Group $pair[0] $clutter ($pair[0] -eq 'historical'))
        $after=@(Load-Group $pair[1] $clutter)
        if ($before.Count -and $after.Count) { Compare-Group $before $after $clutter }
        else { "- 주변 ${clutter}: 완성된 쌍 없음(기준선 $($before.Count), 후보 $($after.Count))." }
    }
    ''
}
foreach ($variant in 'short_hold','lower_carry') {
    "### screen: $variant"
    $stem = "bench_r7_screen_$variant"
    if (!(Test-Path -LiteralPath (Join-Path $Raw "${stem}_summary.json"))) { '- 미완료.'; continue }
    $a=@(Get-Content -LiteralPath (Join-Path $Raw "${stem}.jsonl") | ForEach-Object { $_ | ConvertFrom-Json })
    $expected = if ($variant -eq 'short_hold') { 48 } else { 20 }
    if ($a.Count -ne $expected -or @($a.seed | Sort-Object -Unique).Count -ne $expected) { throw 'Bad screen cardinality' }
    '|주변|기준선|후보|실패→성공|성공→실패|lift SLIP 전→후|place IK_FAIL 전→후|'
    '|---|---:|---:|---:|---:|---:|---:|'
    foreach ($clutter in 0,3) {
        $index=@{}; Load-Group 'base' $clutter | ForEach-Object {$index[$_.seed]=$_}
        $after=@($a | Where-Object clutter -eq $clutter); $before=@($after | ForEach-Object {$index[$_.seed]})
        $n = if ($variant -eq 'short_hold') { 24 } elseif ($clutter -eq 0) { 12 } else { 8 }
        if ($after.Count -ne $n -or $before.Count -ne $n) { throw 'Missing screen pair' }
        $wins=0; $loss=0
        foreach ($row in $after) {
            $old=$index[$row.seed]
            if ($row.excluded -or $row.stage -eq 'error' -or !$old -or $old.arm -ne $row.arm -or
                ($old.spec | ConvertTo-Json -Depth 20 -Compress) -cne ($row.spec | ConvertTo-Json -Depth 20 -Compress)) { throw "Invalid screen row $($row.seed)" }
            if ($row.ok -and !$old.ok) { $wins++ }
            if (!$row.ok -and $old.ok) { $loss++ }
        }
        $slip={ $_.stage -eq 'grasp_lift' -and $_.reason -eq 'GRASP_SLIP' -and $_.skills.grasp_lift.events.stage -eq 'lift' }
        $ik={ $_.stage -eq 'place' -and $_.reason -eq 'IK_FAIL' }
        "|$clutter|$(@($before | Where-Object ok).Count)/$n|$(@($after | Where-Object ok).Count)/$n|$wins|$loss|$(@($before | Where-Object $slip).Count)→$(@($after | Where-Object $slip).Count)|$(@($before | Where-Object $ik).Count)→$(@($after | Where-Object $ik).Count)|"
    }
    ''
}
'### screen: supported_upright'
'|주변|부품|기준선|후보|저점 보정 계획 사용|실패→성공 / 성공→실패|'
'|---|---|---:|---:|---:|---:|'
foreach($c in 0,3){
    $stem="bench_r7_screen_supported_upright_$c"
    if(!(Test-Path -LiteralPath (Join-Path $Raw "${stem}_summary.json"))){"|$c|P04/P06|미완료|미완료|-|-|"; continue}
    $b=@{}; Load-Group 'base' $c | ForEach-Object {$b[$_.seed]=$_}
    $a=@(Get-Content -LiteralPath (Join-Path $Raw "${stem}.jsonl") | ForEach-Object {$_|ConvertFrom-Json})
    if($a.Count -ne 16 -or @($a.seed | Sort-Object -Unique).Count -ne 16){throw 'Invalid upright screen cardinality'}
    foreach($part in 'P04','P06'){
        $rows=@($a | Where-Object part_id -eq $part)
        $wins=0; $loss=0; $success=0; $before=0; $used=0
        foreach($row in $rows){
            $old=$b[$row.seed]
            if(!$old -or $row.stage -eq 'error' -or $row.arm -ne $old.arm -or $row.dest -ne 'put_aside' -or
               ($row.spec | ConvertTo-Json -Depth 20 -Compress) -cne ($old.spec | ConvertTo-Json -Depth 20 -Compress)){throw "Invalid upright screen row $($row.seed)"}
            $before += [int]$old.ok; $success += [int]$row.ok
            $wins += [int]($row.ok -and !$old.ok); $loss += [int](!$row.ok -and $old.ok)
            $used += [int][bool]$row.skills.place.events.r7_supported_upright
        }
        "|$c|$part|$before/$($rows.Count)|$success/$($rows.Count)|$used|$wins / $loss|"
    }
}

'### vertical-exit screens'
'|주변|후보|기준선|후보 성공|실패→성공 / 성공→실패|배치 충돌 전→후|수직 이탈 선택/미해결|'
'|---|---|---:|---:|---:|---:|---:|'
foreach($candidate in 'vertical_exit','vertical_upright','carry_bridge'){
    foreach($c in 0,3){
        $stem="bench_r7_screen_${candidate}_$c"
        if(!(Test-Path -LiteralPath (Join-Path $Raw "${stem}_summary.json"))){"|$c|$candidate|미완료|-|-|-|-|"; continue}
        $a=@(Get-Content -LiteralPath (Join-Path $Raw "${stem}.jsonl") | ForEach-Object {$_|ConvertFrom-Json})
        $n=if($c -eq 0){30}else{37}
        if($a.Count -ne $n -or @($a.seed | Sort-Object -Unique).Count -ne $n){throw 'Invalid vertical screen cardinality'}
        $idx=@{}; Load-Group 'base' $c | ForEach-Object {$idx[$_.seed]=$_}
        $wins=0; $loss=0; $oldOK=0; $newOK=0; $oldCol=0; $newCol=0; $used=0; $noPath=0
        foreach($row in $a){
            $b=$idx[$row.seed]
            if(!$b -or $row.stage -eq 'error' -or $row.arm -ne $b.arm -or
               ($row.spec | ConvertTo-Json -Depth 20 -Compress) -cne ($b.spec | ConvertTo-Json -Depth 20 -Compress)){throw "Invalid vertical screen row $($row.seed): $($row.reason)"}
            $oldOK += [int]$b.ok; $newOK += [int]$row.ok
            $wins += [int]($row.ok -and !$b.ok); $loss += [int](!$row.ok -and $b.ok)
            $oldCol += [int]($b.stage -eq 'place' -and $b.reason -eq 'COLLISION')
            $newCol += [int]($row.stage -eq 'place' -and $row.reason -eq 'COLLISION')
            $events=$row.skills.place.events
            $marker=if($candidate -eq 'carry_bridge'){'r7_carry_bridge'}else{'r7_vertical_exit_m'}
            if($events -and $events.PSObject.Properties[$marker]){
                if($null -eq $events.$marker){$noPath++}else{$used++}
            }
        }
        "|$c|$candidate|$oldOK/$n|$newOK/$n|$wins / $loss|$oldCol→$newCol|$used / $noPath|"
    }
}
