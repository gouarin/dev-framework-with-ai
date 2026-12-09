# Scene 4: an issue, then the agent fixes it in a worktree and stops before
# the commit. Run by demo/record.sh 4, which checks the issue will be #3.
Source demo/tapes/settings.tape
Source demo/tapes/prepare.tape
Source demo/tapes/trust.tape
Hide
Type `cp "$DEMO_TEMPLATE/demo/issue.md" /tmp/issue.md && clear`
Enter
Wait
Show

Type `gh issue create --label bug --title '[Bug]: greet("") returns "Hello, !"' --body-file /tmp/issue.md`
Enter
Wait
Sleep 3s
Type "clear"
Enter
Wait
Type "claude"
Enter
Wait+Screen@1m /bypass permissions/
Sleep 1s
Type "Corrige l’issue #3. Arrête-toi avant le commit."
Enter
Wait+Screen@20m /DONE_AFTER_START/
Sleep 8s
Type "/exit"
Sleep 500ms
Enter
Wait
