;@NoInterrupt
; Natrux pattern: sweeps the field around the sprinkler and ends exactly where it started.
; Made for a sprinkler in the middle of a field (quests in Clover, Stump, Cactus), far from any wall:
; corner patterns such as CornerXSnake need the walls to stop them and drift away without them.
half := 5 * size
row := 2 * size
send "{" TCLRKey " down}{" AFCFBKey " down}"
Walk(Sqrt(2) * half)
send "{" TCLRKey " up}{" AFCFBKey " up}"
loop 3 {
    send "{" AFCLRKey " down}"
    Walk(2 * half)
    send "{" AFCLRKey " up}{" TCFBKey " down}"
    Walk(row)
    send "{" TCFBKey " up}{" TCLRKey " down}"
    Walk(2 * half)
    send "{" TCLRKey " up}"
    if (A_Index < 3) {
        send "{" TCFBKey " down}"
        Walk(row)
        send "{" TCFBKey " up}"
    }
}
send "{" AFCLRKey " down}{" AFCFBKey " down}"
Walk(Sqrt(2) * half)
send "{" AFCLRKey " up}{" AFCFBKey " up}"
