If (HiveBees >= 25) && (MoveMethod = "cannon")
{
    nm_gotoramp()
    nm_gotocannon()
    send "{e down}"
    HyperSleep(100)
    send "{e up}{" LeftKey " down}"
    HyperSleep(1850)
    send "{space 2}"
    HyperSleep(2750)
    send "{" LeftKey " up}{" BackKey " down}"
    HyperSleep(1150)
    send "{" BackKey " up}{space}{" RotRight " 4}"
    Sleep 2000
    nm_Walk(20, FwdKey, LeftKey)
    nm_Walk(10, FwdKey)
    nm_Walk(7, BackKey, RightKey)
}
else {
    nm_gotoramp()
    nm_Walk(67.5, BackKey, LeftKey)
    send "{" RotRight " 4}"
    nm_Walk(30, FwdKey)
    nm_Walk(20, FwdKey, RightKey)
    send "{" RotRight " 2}"
    nm_Walk(43.5, FwdKey)
    nm_Walk(18, RightKey)
    nm_Walk(6, FwdKey)
    send "{" RotLeft " 2}"
    nm_Walk(66, FwdKey)
    nm_Walk(19, FwdKey, LeftKey)
    nm_Walk(7, BackKey, RightKey)
}
;path 230212 zaappiix
;path 230729 noobyguy: If (HiveBees < 25) && (MoveMethod = "cannon") & walk path
;path ferox7274: cannon path
;Natrux: cannon flight taken from gtf-pineapple. The old one turned the camera in mid-air, which is
;slower under Sober: the glider opened after landing on Mountain Top, then it walked into the Sticker Printer
