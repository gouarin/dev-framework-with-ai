# Scene 5: the same session finishes the work: commit, pr-finish, push, pull
# request, checks. Run by demo/record.sh 5.
Source demo/tapes/settings.tape
Source demo/tapes/prepare.tape
Show

Type "claude -c"
Enter
Wait+Screen@1m /bypass permissions/
Sleep 1s
Type "Termine le travail et ouvre la pull request."
Enter
Wait+Screen@20m /DONE_AFTER_START/
Sleep 8s
Type "/exit"
Sleep 500ms
Enter
Wait
